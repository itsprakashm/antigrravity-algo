
from flask import Flask, jsonify, request
from flask_cors import CORS
from config import Config, ProductionConfig
from models import db, TradeInfo
from auth_angel import AngelAuth
from execution import ExecutionManager
from strategy_engine import StrategyEngine
import logging
import threading
import time
from datetime import datetime
from api_debug_logger import api_logger
import sys
import os
if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception as e:
        print(f"Warning: Failed to set UTF-8 encoding: {e}")

# Setup Logging
# Setup Logging
# Suppress most logs by default (WARNING), but allow INFO for specific modules
logging.basicConfig(level=logging.WARNING, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

# Configure Historical Data Service to show INFO logs
historical_logger = logging.getLogger('historical_data_service')
historical_logger.setLevel(logging.INFO)
historical_logger.addHandler(logging.StreamHandler(sys.stdout))

from flask_socketio import SocketIO, emit

# WebSocket Ticker Import REMOVED (Replaced by WebSocketPriceService)
# from websocket_ticker import start_websocket_ticker_thread

app = Flask(__name__)
app.config.from_object(ProductionConfig)
CORS(app, resources={r"/*": {"origins": "*"}})
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Server Error: {error}")
    return jsonify({'error': 'Internal Server Error', 'details': str(error)}), 500

@app.errorhandler(Exception)
def unhandled_exception(e):
    logger.error(f"Unhandled Exception: {e}")
    return jsonify({'error': 'Unhandled Exception', 'details': str(e)}), 500

# Init DB
db.init_app(app)

from backtest_engine import BacktestEngine
from data_loader import DataLoader
from live_engine import LiveTradingEngine
from option_greeks_service import OptionGreeksService
from historical_data_service import HistoricalDataService
from pcr_service import PCRService

# Global instances
angel_auth = AngelAuth(
    api_key=app.config['ANGEL_API_KEY'],
    client_id=app.config['ANGEL_CLIENT_ID'],
    pin=app.config['ANGEL_PIN'],
    totp_key=app.config['ANGEL_TOTP_KEY']
)

# NOTE: No automatic login here!
# Backend starts in "logged out" state
# User MUST login via frontend (/login endpoint)
# All services will wait for valid session from frontend
logger.info("🔌 Backend initialized - waiting for frontend login")

# Initialize risk_manager first (needed by execution_manager for transaction costs)
from risk_manager import RiskManager
risk_manager = RiskManager()

# Pass risk_manager to execution_manager for PnL cost calculation
execution_manager = ExecutionManager(angel_auth, risk_manager)

strategy_engine = StrategyEngine()
data_loader = DataLoader(angel_auth)
backtest_engine = BacktestEngine(angel_auth)
historical_service = HistoricalDataService(angel_auth)

# --- MYSQL DATABASE SERVICE ---
# Initialize MySQL for advanced analytics and data storage
mysql_db = None
try:
    from mysql_service import get_mysql_service, MYSQL_AVAILABLE
    from config import MYSQL_CONFIG
    
    logger.info(f"🔍 MySQL Connector Available: {MYSQL_AVAILABLE}")
    logger.info(f"🔍 MySQL Config: {MYSQL_CONFIG}")
    
    if MYSQL_AVAILABLE:
        mysql_db = get_mysql_service(MYSQL_CONFIG)
        if mysql_db and mysql_db.pool:
            logger.info(f"✅ MySQL database connected for analytics (Pool: {mysql_db.pool})")
        elif mysql_db:
            logger.warning(f"⚠️ MySQL service created but pool is None")
        else:
            logger.warning("⚠️ MySQL service is None")
    else:
        logger.warning("⚠️ MySQL connector not installed, using SQLite only")
        
except Exception as e:
    logger.error(f"❌ MySQL initialization failed: {e}")
    import traceback
    traceback.print_exc()
    mysql_db = None

# Make MySQL service available globally
app.config['MYSQL_DB'] = mysql_db

# --- NEW WEBSOCKET ARCHITECTURE ---
from websocket_price_service import WebSocketPriceService
from instrument_master_resolver import InstrumentMasterResolver
from atm_option_service import ATMOptionService

# Initialize Resolver
instrument_resolver = InstrumentMasterResolver(app)

# Initialize ATM Service
atm_service = ATMOptionService()

# Initialize WebSocket Service
ws_price_service = WebSocketPriceService(
    angel_auth, 
    socketio, 
    app.config, 
    instrument_resolver,
    atm_service,
    mysql_db  # Pass MySQL service for data storage
)

# Initialize Live Engine (Injected with WS Service and Historical Service)
live_engine = LiveTradingEngine(
    app, 
    angel_auth, 
    strategy_engine, 
    execution_manager, 
    data_loader,
    ws_price_service,
    historical_service,
    None  # vix_service - will be set after initialization
)

# Initialize Option Greeks Service (PHASE 1 & 2)
greeks_service = OptionGreeksService(angel_auth)

# Initialize PCR Service (PHASE 2 & 4)
pcr_service = PCRService(angel_auth, greeks_service)

# Initialize VIX Service (Volatility Management)
from vix_service import VIXService
vix_service = VIXService(ws_price_service, angel_auth)

# Initialize Market Analysis Service (Support/Resistance, Targets)
from market_analysis_service import MarketAnalysisService
# Initialize Market Analysis Service (Support/Resistance, Targets)
from market_analysis_service import MarketAnalysisService
market_analysis_service = MarketAnalysisService(historical_service, ws_price_service, greeks_service)

# --- HYBRID CANDLE SERVICE (NEW) ---
from candle_service import CandleService
candle_service = CandleService(historical_service, app.config.get('INSTRUMENTS'), mysql_db)

# Wire WebSocket updates to Candle Service
def on_websocket_tick(token, symbol, price):
    # Only forward ticks if we track them in candle service (optimization)
    # The CandleService handles its own filtering via token lookup
    candle_service.on_tick(token, price, volume=0)

ws_price_service.register_price_callback(on_websocket_tick)

# Initialize Signal Analysis Service (Trading Logic Transparency)
from signal_analysis_service import SignalAnalysisService
signal_analysis_service = SignalAnalysisService(
    historical_service,
    strategy_engine,
    ws_price_service,
    pcr_service,
    vix_service,
    app.config.get('INSTRUMENTS'),
    candle_service # Inject new dependency
)

# Inject VIX service into LiveEngine
live_engine.vix_service = vix_service

# -------------------------------------------------------------------
# PRODUCTION CONFIG VALIDATION
# -------------------------------------------------------------------

def validate_production_config():
    """
    Validate critical configuration on startup.
    Prevents deployment with missing critical settings.
    """
    required_configs = {
        'ANGEL_API_KEY': app.config.get('ANGEL_API_KEY'),
        'ANGEL_CLIENT_ID': app.config.get('ANGEL_CLIENT_ID'),
        'TELEGRAM_BOT_TOKEN': Config.TELEGRAM_BOT_TOKEN,
        'TELEGRAM_CHAT_ID': Config.TELEGRAM_CHAT_ID,
    }
    
    missing = [k for k, v in required_configs.items() if not v]
    
    if missing:
        error_msg = f"❌ CRITICAL CONFIG MISSING: {', '.join(missing)}"
        logger.error(error_msg)
        logger.error("Please check backend/.env file")
        raise ValueError(error_msg)
    
    # Validate numeric configs
    try:
        assert isinstance(Config.MAX_TRADES_PER_DAY, int) and Config.MAX_TRADES_PER_DAY > 0
        assert isinstance(Config.MAX_LOSS_PER_DAY, (int, float)) and Config.MAX_LOSS_PER_DAY > 0
        assert isinstance(Config.MIN_CONFIDENCE_THRESHOLD, int) and 0 <= Config.MIN_CONFIDENCE_THRESHOLD <= 100
    except (AssertionError, TypeError) as e:
        error_msg = f"❌ INVALID CONFIG VALUES: Check MAX_TRADES_PER_DAY, MAX_LOSS_PER_DAY, MIN_CONFIDENCE_THRESHOLD"
        logger.error(error_msg)
        raise ValueError(error_msg)
    
    logger.info("✅ Production configuration validated successfully")
    logger.info(f"   MAX_TRADES_PER_DAY: {Config.MAX_TRADES_PER_DAY}")
    logger.info(f"   MAX_LOSS_PER_DAY: ₹{Config.MAX_LOSS_PER_DAY}")
    logger.info(f"   MIN_CONFIDENCE_THRESHOLD: {Config.MIN_CONFIDENCE_THRESHOLD}")

# Validate configuration on startup
try:
    validate_production_config()
except ValueError as e:
    logger.critical(f"🚨 STARTUP ABORTED: {e}")
    logger.critical("Fix configuration in .env file and restart")
    # Don't exit - let supervisors handle restart, but log prominently

# NOTE: Angel One login already handled by prefetch_historical_data()
# No need for duplicate auto-login here - it creates conflicting sessions
# The pre-fetch function logs in and fetches data successfully
# logger.info("✅ Using session from historical data pre-fetch (no duplicate login)") - REMOVED

# -------------------------------------------------------------------
# ROUTES
# -------------------------------------------------------------------

@app.route('/health', methods=['GET'])
def health():
    # Self-Healing: If logged in but WS dead, try to restart
    ws_status = ws_price_service.is_connected()
    if angel_auth.auth_data.get('jwtToken') and not ws_status:
        if not ws_price_service.running:
             logger.warning("🚑 Self-Healing: Restarting WebSocket service...")
             threading.Thread(target=ws_price_service.start, daemon=True).start()

    return jsonify({
        'status': 'ok', 
        'mode': 'PAPER' if execution_manager.is_paper else 'LIVE',
        'ws_connected': ws_status
    })

@app.route('/force-ws-start', methods=['POST'])
def force_ws_start():
    """Manual trigger to start WebSocket"""
    if ws_price_service.running:
        return jsonify({'status': 'Already Running'})
    
    threading.Thread(target=ws_price_service.start, daemon=True).start()
    return jsonify({'status': 'Triggered'})


@app.route('/api/signal-status', methods=['GET'])
def get_signal_status():
    """
    Returns latest signal status for all instruments
    Used by UI to display current signal analysis
    """
    try:
        # Return latest signals from live_engine cache
        return jsonify({
            'status': 'OK',
            'signals': live_engine.latest_signals,
            'timestamp': datetime.now().isoformat()
        }), 200
    except Exception as e:
        logger.error(f"Signal status error: {e}")
        return jsonify({
            'status': 'ERROR',
            'error': str(e),
            'signals': {}
        }), 500

@app.route('/api/latest-signals', methods=['GET'])
def get_latest_signals():
    """
    Returns latest signal from database for each symbol
    Fetches from SignalHistory table for persistent signal display
    """
    try:
        from models import SignalHistory
        from sqlalchemy import func
        import json
        
        with app.app_context():
            # Get latest signal for each symbol using subquery
            subquery = db.session.query(
                SignalHistory.symbol,
                func.max(SignalHistory.timestamp).label('max_timestamp')
            ).group_by(SignalHistory.symbol).subquery()
            
            latest_signals = db.session.query(SignalHistory).join(
                subquery,
                db.and_(
                    SignalHistory.symbol == subquery.c.symbol,
                    SignalHistory.timestamp == subquery.c.max_timestamp
                )
            ).all()
            
            # Format response
            signals_dict = {}
            for signal in latest_signals:
                signals_dict[signal.symbol] = {
                    'action': signal.action,
                    'confidence': signal.confidence,
                    'score': signal.score,
                    'ignition_score': signal.ignition_score,
                    'timestamp': signal.timestamp.isoformat(),
                    'reasons': json.loads(signal.reasons) if signal.reasons else {}
                }
            
            return jsonify({
                'status': 'OK',
                'signals': signals_dict,
                'timestamp': datetime.now().isoformat()
            }), 200
            
    except Exception as e:
        logger.error(f"Latest signals error: {e}", exc_info=True)
        return jsonify({
            'status': 'ERROR',
            'error': str(e),
            'signals': {}
        }), 500

@app.route('/api/signal-statistics', methods=['GET'])
def get_signal_statistics():
    """
    Phase 5: Signal Statistics for Reports
    Returns total signals today, CALL/PUT/HOLD counts, skipped signals
    """
    try:
        from models import SignalHistory
        from sqlalchemy import func
        from datetime import date
        
        with app.app_context():
            today = date.today()
            
            # Total signals today
            total_signals = db.session.query(SignalHistory).filter(
                func.date(SignalHistory.timestamp) == today
            ).count()
            
            # Count by action type
            action_counts = db.session.query(
                SignalHistory.action,
                func.count(SignalHistory.id).label('count')
            ).filter(
                func.date(SignalHistory.timestamp) == today
            ).group_by(SignalHistory.action).all()
            
            # Convert to dict
            counts = {'CALL': 0, 'PUT': 0, 'HOLD': 0, 'SKIPPED': 0}
            for action, count in action_counts:
                counts[action] = count
            
            # Signals with low confidence (< 55)
            low_confidence_signals = db.session.query(SignalHistory).filter(
                func.date(SignalHistory.timestamp) == today,
                SignalHistory.confidence < 55
            ).count()
            
            return jsonify({
                'status': 'OK',
                'date': today.isoformat(),
                'statistics': {
                    'total_signals': total_signals,
                    'call_count': counts['CALL'],
                    'put_count': counts['PUT'],
                    'hold_count': counts['HOLD'],
                    'skipped_count': counts['SKIPPED'],
                    'low_confidence_count': low_confidence_signals,
                    'actionable_signals': counts['CALL'] + counts['PUT']
                }
            }), 200
            
    except Exception as e:
        logger.error(f"Signal statistics error: {e}", exc_info=True)
        return jsonify({
            'status': 'ERROR',
            'error': str(e)
        }), 500

@app.route('/api/signal-analytics', methods=['GET'])
def get_signal_analytics():
    """
    Phase 6: Analytics Layer
    Returns:
    1. Ignition score vs PnL correlation
    2. Confidence vs win rate
    3. Signals generated vs trades taken
    """
    try:
        from models import SignalHistory, TradeInfo
        from sqlalchemy import func
        from datetime import date, timedelta
        import json
        
        with app.app_context():
            # Get date range (default: last 7 days)
            days = int(request.args.get('days', 7))
            start_date = date.today() - timedelta(days=days)
            
            # 1. Ignition Score vs PnL
            # Join signals with trades to correlate ignition score with PnL
            ignition_pnl = db.session.query(
                SignalHistory.ignition_score,
                TradeInfo.pnl,
                TradeInfo.status
            ).join(
                TradeInfo,
                db.and_(
                    SignalHistory.symbol == TradeInfo.symbol,
                    func.date(SignalHistory.timestamp) == TradeInfo.date
                )
            ).filter(
                TradeInfo.status == 'CLOSED',
                TradeInfo.pnl.isnot(None),
                func.date(SignalHistory.timestamp) >= start_date
            ).all()
            
            # Calculate average PnL by ignition score ranges
            ignition_ranges = {
                '0-60': {'total_pnl': 0, 'count': 0, 'wins': 0},
                '60-75': {'total_pnl': 0, 'count': 0, 'wins': 0},
                '75-85': {'total_pnl': 0, 'count': 0, 'wins': 0},
                '85-100': {'total_pnl': 0, 'count': 0, 'wins': 0}
            }
            
            for score, pnl, status in ignition_pnl:
                if score < 60:
                    key = '0-60'
                elif score < 75:
                    key = '60-75'
                elif score < 85:
                    key = '75-85'
                else:
                    key = '85-100'
                
                ignition_ranges[key]['total_pnl'] += pnl
                ignition_ranges[key]['count'] += 1
                if pnl > 0:
                    ignition_ranges[key]['wins'] += 1
            
            # Calculate averages
            for key in ignition_ranges:
                if ignition_ranges[key]['count'] > 0:
                    ignition_ranges[key]['avg_pnl'] = ignition_ranges[key]['total_pnl'] / ignition_ranges[key]['count']
                    ignition_ranges[key]['win_rate'] = (ignition_ranges[key]['wins'] / ignition_ranges[key]['count']) * 100
                else:
                    ignition_ranges[key]['avg_pnl'] = 0
                    ignition_ranges[key]['win_rate'] = 0
            
            # 2. Confidence vs Win Rate
            confidence_winrate = db.session.query(
                SignalHistory.confidence,
                TradeInfo.pnl
            ).join(
                TradeInfo,
                db.and_(
                    SignalHistory.symbol == TradeInfo.symbol,
                    func.date(SignalHistory.timestamp) == TradeInfo.date
                )
            ).filter(
                TradeInfo.status == 'CLOSED',
                TradeInfo.pnl.isnot(None),
                func.date(SignalHistory.timestamp) >= start_date
            ).all()
            
            # Group by confidence ranges
            confidence_ranges = {
                '45-55': {'wins': 0, 'total': 0},
                '55-65': {'wins': 0, 'total': 0},
                '65-75': {'wins': 0, 'total': 0},
                '75+': {'wins': 0, 'total': 0}
            }
            
            for conf, pnl in confidence_winrate:
                if conf < 55:
                    key = '45-55'
                elif conf < 65:
                    key = '55-65'
                elif conf < 75:
                    key = '65-75'
                else:
                    key = '75+'
                
                confidence_ranges[key]['total'] += 1
                if pnl > 0:
                    confidence_ranges[key]['wins'] += 1
            
            # Calculate win rates
            for key in confidence_ranges:
                if confidence_ranges[key]['total'] > 0:
                    confidence_ranges[key]['win_rate'] = (confidence_ranges[key]['wins'] / confidence_ranges[key]['total']) * 100
                else:
                    confidence_ranges[key]['win_rate'] = 0
            
            # 3. Signals Generated vs Trades Taken
            total_signals = db.session.query(SignalHistory).filter(
                func.date(SignalHistory.timestamp) >= start_date
            ).count()
            
            actionable_signals = db.session.query(SignalHistory).filter(
                func.date(SignalHistory.timestamp) >= start_date,
                SignalHistory.action.in_(['CALL', 'PUT'])
            ).count()
            
            trades_taken = db.session.query(TradeInfo).filter(
                TradeInfo.date >= start_date
            ).count()
            
            conversion_rate = (trades_taken / actionable_signals * 100) if actionable_signals > 0 else 0
            
            return jsonify({
                'status': 'OK',
                'period': f'Last {days} days',
                'analytics': {
                    'ignition_score_vs_pnl': ignition_ranges,
                    'confidence_vs_winrate': confidence_ranges,
                    'signal_conversion': {
                        'total_signals': total_signals,
                        'actionable_signals': actionable_signals,
                        'trades_taken': trades_taken,
                        'conversion_rate': round(conversion_rate, 2)
                    }
                }
            }), 200
            
    except Exception as e:
        logger.error(f"Signal analytics error: {e}", exc_info=True)
        return jsonify({
            'status': 'ERROR',
            'error': str(e)
        }), 500

@app.route('/set-mode', methods=['POST'])
def set_trading_mode():
    """
    Switch between PAPER and LIVE trading modes
    
    Body: {"mode": "PAPER" | "LIVE"}
    """
    try:
        data = request.get_json()
        mode = data.get('mode', 'PAPER').upper()
        
        if mode not in ['PAPER', 'LIVE']:
            return jsonify({'status': 'ERROR', 'error': 'Invalid mode. Use PAPER or LIVE'}), 400
        
        execution_manager.is_paper = (mode == 'PAPER')
        logger.info(f"🔄 Trading mode switched to: {mode}")
        
        return jsonify({'status': 'OK', 'mode': mode}), 200
    except Exception as e:
        logger.error(f"Mode switch error: {e}")
        return jsonify({'status': 'ERROR', 'error': str(e)}), 500


@app.route('/logout', methods=['POST'])
def logout():
    """Logout and clear ALL session data - Complete cleanup"""
    try:
        logger.info("🚪 Logout requested - clearing all session data...")
        
        # 1. Stop WebSocket if running
        if ws_price_service and hasattr(ws_price_service, 'disconnect'):
            try:
                ws_price_service.disconnect()
                logger.info("✅ WebSocket disconnected")
            except Exception as e:
                logger.warning(f"WebSocket disconnect warning: {e}")
        
        # 2. Clear angel_auth session data in memory
        angel_auth.auth_data = {}
        angel_auth.smart_api = None
        logger.info("✅ Cleared session from memory")
        
        # 3. Delete token file from disk
        import os
        token_file = os.path.join(os.getcwd(), "angel_tokens.json")
        if os.path.exists(token_file):
            os.remove(token_file)
            logger.info(f"✅ Deleted {token_file}")
        else:
            logger.info("ℹ️ No token file to delete")
        
        logger.info("✅ Complete logout successful - all session data cleared")
        api_logger.log_api_call('/logout', 'POST', {}, {'status': 'success'}, 200)
        
        return jsonify({
            'status': 'success',
            'message': 'Logged out successfully. All session data cleared. Please login again.'
        })
        
    except Exception as e:
        logger.error(f"❌ Logout error: {e}")
        api_logger.log_api_call('/logout', 'POST', {}, {'status': 'error', 'error': str(e)}, 500)
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/token-diagnostic', methods=['GET'])
def token_diagnostic():
    """Diagnostic endpoint to check token matching"""
    try:
        # Get tokens from DB
        nifty_db_token = instrument_resolver.get_futures_token('NIFTY')
        bn_db_token = instrument_resolver.get_futures_token('BANKNIFTY')
        
        # Get price for NIFTY from WebSocket
        nifty_ws_price = ws_price_service.get_price(nifty_db_token, max_age_seconds=60)
        bn_ws_price = ws_price_service.get_price(bn_db_token, max_age_seconds=60)
        
        return jsonify({
            'database_tokens': {
                'NIFTY': nifty_db_token,
                'BANKNIFTY': bn_db_token
            },
            'websocket_status': {
                'connected': ws_price_service.is_connected(),
                'futures_tokens': ws_price_service.futures_tokens,
                'prices_count': len(ws_price_service.prices),
                'subscribed_count': len(ws_price_service.subscribed_tokens)
            },
            'price_lookup': {
                'NIFTY': {
                    'token': nifty_db_token,
                    'price': nifty_ws_price,
                    'found': nifty_ws_price is not None
                },
                'BANKNIFTY': {
                    'token': bn_db_token,
                    'price': bn_ws_price,
                    'found': bn_ws_price is not None
                }
            }
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/mysql-diagnostic', methods=['GET'])
def mysql_diagnostic():
    """Diagnostic endpoint to check MySQL integration"""
    try:
        return jsonify({
            'app_mysql_db': mysql_db is not None,
            'ws_mysql_db': ws_price_service.mysql_db is not None,
            'ws_connected': ws_price_service.is_connected(),
            'prices_count': len(ws_price_service.prices),
            'mysql_test': 'Run test_mysql_direct.py to verify MySQL storage works'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/positions', methods=['GET'])
def get_current_positions():
    """Get all open positions for dashboard (Active Positions Panel)"""
    try:
        # Fetch trades with status OPEN
        open_trades = TradeInfo.query.filter_by(status='OPEN').all()
        
        trades_list = []
        
        for t in open_trades:
            # Get REAL-TIME LTP from WebSocket
            ltp = ws_price_service.get_price(t.instrument_token) or 0
            
            trades_list.append({
                'id': t.id,
                'symbol': t.symbol,
                'trading_symbol': t.trading_symbol,
                'qty': t.quantity,
                'entry_price': t.entry_price,
                'ltp': ltp, 
                'pnl': (ltp - t.entry_price) * t.quantity if ltp > 0 else 0,
                'sl': t.stop_loss,
                'target': t.target
            })

        # Calculate Realized P&L for Today
        today = datetime.now().date()
        closed_trades = TradeInfo.query.filter(
            TradeInfo.status == 'CLOSED',
            TradeInfo.date == today
        ).all()
        
        realized_pnl = sum([t.pnl if t.pnl else 0 for t in closed_trades])

        return jsonify({
            'positions': trades_list,
            'today_pnl': realized_pnl
        })
    except Exception as e:
        logger.error(f"Positions Fetch Error: {e}")
        return jsonify({'positions': [], 'today_pnl': 0, 'error': str(e)})


@app.route('/close-trade/<int:trade_id>', methods=['POST'])
def close_trade(trade_id):
    """
    Manually close a trade
    
    Body: {
        "exit_price": float (optional, defaults to entry price),
        "exit_reason": str (optional, defaults to "MANUAL_CLOSE")
    }
    """
    try:
        trade = TradeInfo.query.get(trade_id)
        
        if not trade:
            return jsonify({'success': False, 'error': 'Trade not found'}), 404
        
        if trade.status == 'CLOSED':
            return jsonify({'success': False, 'error': 'Trade already closed'}), 400
        
        data = request.get_json() or {}
        exit_price = data.get('exit_price', trade.entry_price)
        exit_reason = data.get('exit_reason', 'MANUAL_CLOSE')
        
        # Close the trade
        trade.status = 'CLOSED'
        trade.exit_price = exit_price
        trade.exit_reason = exit_reason
        trade.pnl = (exit_price - trade.entry_price) * trade.quantity
        
        db.session.commit()
        
        logger.info(f"✅ Trade {trade_id} closed manually: {trade.symbol} P&L: ₹{trade.pnl}")
        
        return jsonify({
            'success': True,
            'trade_id': trade_id,
            'symbol': trade.symbol,
            'pnl': trade.pnl,
            'exit_reason': exit_reason
        })
        
    except Exception as e:
        logger.error(f"Close trade error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500



# -------------------------------------------------------------------
# PHASE 1: OPTION GREEKS HEALTH CHECK API
# -------------------------------------------------------------------

@app.route('/health/option-greeks', methods=['GET'])
def option_greeks_health():
    """
    PHASE 1: Validate Option Greek data from Angel One
    
    This endpoint is ONLY for validation & debugging.
    It does NOT place trades or affect trading logic.
    
    Query Params:
        underlying: "NIFTY" or "BANKNIFTY" (default: "NIFTY")
        expiry: Optional expiry date "25JAN2024". If omitted, uses next weekly expiry.
    
    Returns:
        {
            "status": "OK" | "ERROR",
            "underlying": str,
            "expiry": str,
            "summary": {...},
            "error": str (if status == ERROR)
        }
    """
    try:
        underlying = request.args.get('underlying', 'NIFTY').upper()
        expiry = request.args.get('expiry')
        
        # Validate underlying
        if underlying not in ['NIFTY', 'BANKNIFTY']:
            return jsonify({
                'status': 'ERROR',
                'error': f'Invalid underlying: {underlying}. Must be NIFTY or BANKNIFTY'
            }), 400
        
        # Get next expiry if not provided
        if not expiry:
            expiry = greeks_service.get_next_expiry(underlying)
            if not expiry:
                return jsonify({
                    'status': 'ERROR',
                    'underlying': underlying,
                    'error': 'Could not determine next expiry date'
                }), 500
        
        logger.info(f"Greeks Health Check requested: {underlying} {expiry}")
        
        # Run health validation
        result = greeks_service.validate_greeks_health(underlying, expiry)
        
        # Return appropriate status code
        if result['status'] == 'OK':
            return jsonify(result), 200
        else:
            return jsonify(result), 503  # Service Unavailable
            
    except Exception as e:
        logger.error(f"Greeks Health Check Exception: {e}")
        return jsonify({
            'status': 'ERROR',
            'error': f'Exception: {str(e)}'
        }), 500

# -------------------------------------------------------------------
# PHASE 2: PCR HEALTH CHECK API
# -------------------------------------------------------------------

@app.route('/health/pcr', methods=['GET'])
def pcr_health():
    """
    PHASE 2: Validate Put-Call Ratio (PCR) Data
    
    Query Params:
        underlying: "NIFTY" or "BANKNIFTY" (default: "NIFTY")
    
    Returns:
        {
            "status": "OK" | "ERROR",
            "pcr": float,
            "bias": "BULLISH" | "BEARISH" | "NEUTRAL",
            "summary": { ... }
        }
    """
    try:
        underlying = request.args.get('underlying', 'NIFTY').upper()
        
        if underlying not in ['NIFTY', 'BANKNIFTY']:
            return jsonify({'status': 'ERROR', 'error': 'Invalid underlying'}), 400
            
        result = pcr_service.get_pcr(underlying)
        
        if result['status'] == 'OK':
            return jsonify(result), 200
        else:
            return jsonify(result), 503
            
    except Exception as e:
        logger.error(f"PCR Health Exception: {e}")
        return jsonify({'status': 'ERROR', 'error': str(e)}), 500

# -------------------------------------------------------------------
# VIX HEALTH CHECK API
# -------------------------------------------------------------------

@app.route('/health/vix', methods=['GET'])
def vix_health():
    """
    Get India VIX status and risk management recommendations
    
    Returns:
        {
            "status": "OK" | "ERROR",
            "vix": float,
            "regime": "VERY_LOW" | "LOW" | "NORMAL" | "ELEVATED" | "HIGH",
            "position_size_multiplier": float,
            "trade_allowed": bool,
            "recommendation": str
        }
    """
    try:
        result = vix_service.get_vix_summary()
        
        if result['status'] == 'OK':
            return jsonify(result), 200
        else:
            return jsonify(result), 503
            
    except Exception as e:
        logger.error(f"VIX Health Exception: {e}")
        return jsonify({'status': 'ERROR', 'error': str(e)}), 500

# -------------------------------------------------------------------
# MARKET ANALYSIS API (REAL DATA)
# -------------------------------------------------------------------

@app.route('/market-analysis/<symbol>', methods=['GET'])
def get_market_analysis(symbol):
    """
    Get real-time market analysis for NIFTY or BANKNIFTY
    
    Provides:
    - Support & Resistance (from yesterday's H/L/C)
    - Market Trend (from Supertrend 15m)
    - ATM Strike
    - Current prices
    
    Returns:
        {
            'symbol': str,
            'fut_price': float,
            'spot_price': float,
            'trend': 'BULLISH' | 'BEARISH' | 'NEUTRAL',
            'support_resistance': {
                'r2': float,
                'r1': float,
                'pp': float,
                's1': float,
                's2': float
            },
            'atm_strike': int
        }
    """
    try:
        symbol = symbol.upper()
        
        if symbol not in ['NIFTY', 'BANKNIFTY']:
            return jsonify({'status': 'ERROR', 'error': 'Invalid symbol'}), 400
        
        # Get futures token
        fut_token = instrument_resolver.get_futures_token(symbol)
        if not fut_token:
            logger.error(f"❌ Futures token not found for {symbol}")
            return jsonify({'status': 'ERROR', 'error': 'Futures token not found'}), 404
        
        logger.info(f"📊 Market analysis request for {symbol} (token: {fut_token})")
        
        # Get analysis
        result = market_analysis_service.get_market_analysis(symbol, fut_token)
        
        logger.info(f"Market analysis result: {result.get('status')}")
        
        if result['status'] == 'OK':
            return jsonify(result), 200
        else:
            logger.error(f"❌ Market analysis service returned ERROR for {symbol}: {result.get('error', 'Unknown error')}")
            return jsonify(result), 503
            
    except Exception as e:
        logger.error(f"❌ Market analysis endpoint exception for {symbol}: {e}", exc_info=True)
        return jsonify({'status': 'ERROR', 'error': str(e)}), 500

@app.route('/option-target/<symbol>/<int:strike>/<option_type>', methods=['GET'])
def get_option_target(symbol, strike, option_type):
    """
    Get real option target based on Greeks and current premium
    
    Args:
        symbol: NIFTY or BANKNIFTY
        strike: Strike price
        option_type: CE or PE
        
    Query Params:
        expiry: Optional expiry date (format: DDMMMYYYY). If not provided, uses current week expiry.
    
    Returns:
        {
            'status': 'OK',
            'premium': float,  # Current LTP from WebSocket
            'target': float,   # Calculated 2R target
            'stop_loss': float,  # 50% SL
            'risk_reward': float,  # 2.0
            'probability': float  # Win % from delta
        }
    """
    try:
        symbol = symbol.upper()
        option_type = option_type.upper()
        
        if symbol not in ['NIFTY', 'BANKNIFTY']:
            return jsonify({'status': 'ERROR', 'error': 'Invalid symbol'}), 400
            
        if option_type not in ['CE', 'PE']:
            return jsonify({'status': 'ERROR', 'error': 'Invalid option type'}), 400
        
        # Get expiry
        expiry_str = request.args.get('expiry')
        if expiry_str:
            from datetime import datetime
            expiry_date = datetime.strptime(expiry_str, "%d%b%Y")
        else:
            expiry_date = instrument_resolver.get_current_expiry(symbol)
        
        if not expiry_date:
            return jsonify({'status': 'ERROR', 'error': 'Expiry not found'}), 404
        
        # Get target calculation
        result = market_analysis_service.get_option_target(symbol, strike, option_type, expiry_date)
        
        if result['status'] == 'OK':
            return jsonify(result), 200
        else:
            return jsonify(result), 503
            
    except Exception as e:
        logger.error(f"Option target error: {e}")
        return jsonify({'status': 'ERROR', 'error': str(e)}), 500

@app.route('/signal-analysis/<symbol>', methods=['GET'])
def get_signal_analysis(symbol):
    """
    Get detailed signal analysis showing all trading conditions
    
    Returns:
        {
            'status': 'OK',
            'symbol': 'NIFTY',
            'current_price': float,
            'conditions': {
                'supertrend_5m': {'current': 'BULLISH', 'required': str, 'status': 'PASS/FAIL'},
                'rsi': {'current': 45, 'required': str, 'status': 'PASS/FAIL'},
                'volume': {'current': int, 'required': str, 'status': 'PASS/FAIL'},
                'pcr': {'current': float, 'required': str, 'status': 'PASS/FAIL'},
                'vix': {'current': float, 'required': str, 'status': 'PASS/FAIL'},
                'entry_score': {'current': int, 'required': str, 'status': 'PASS/FAIL'}
            },
            'verdict': {
                'action': 'BUY' | 'SELL' | 'WAIT',
                'confidence': 'HIGH' | 'MEDIUM' | 'LOW',
                'reason': str,
                'blocking_conditions': [str]
            }
        }
    """
    try:
        symbol = symbol.upper()
        
        if symbol not in ['NIFTY', 'BANKNIFTY']:
            return jsonify({'status': 'ERROR', 'error': 'Invalid symbol'}), 400
        
        # Get futures token
        fut_token = instrument_resolver.get_futures_token(symbol)
        if not fut_token:
            logger.error(f"❌ Futures token not found for {symbol}")
            return jsonify({'status': 'ERROR', 'error': 'Futures token not found'}), 404
        
        logger.info(f"🔍 Signal analysis request for {symbol} (token: {fut_token})")
        
        # Get analysis
        result = signal_analysis_service.get_signal_analysis(symbol, fut_token)
        
        logger.info(f"Signal analysis result: {result.get('status')}")
        
        if result['status'] == 'OK':
            return jsonify(result), 200
        else:
            logger.error(f"❌ Signal analysis service returned ERROR for {symbol}: {result.get('error', 'Unknown error')}")
            return jsonify(result), 503
            
    except Exception as e:
        logger.error(f"❌ Signal analysis endpoint exception for {symbol}: {e}", exc_info=True)
        return jsonify({'status': 'ERROR', 'error': str(e)}), 500

@app.route('/debug-candle', methods=['GET'])
def debug_candle():
    """
    Manual debug endpoint for fetching candles.
    Query Params:
        token: Instrument token (default: 59182)
        exchange: NSE or NFO (default: NFO)
        interval: FIVE_MINUTE, FIFTEEN_MINUTE, ONE_DAY (default: FIFTEEN_MINUTE)
        days: Days back (default: 5)
    """
    try:
        token = request.args.get('token', '59182')
        exchange = request.args.get('exchange', 'NFO')
        interval = request.args.get('interval', 'FIFTEEN_MINUTE')
        days = int(request.args.get('days', 5))
        
        now = datetime.now()
        from_date = now - timedelta(days=days)
        
        logger.info(f"🐞 DEBUG CANDLE: {token} {exchange} {interval} {from_date} to {now}")
        
        # Bypass get_candles wrapper to get RAW response if possible, 
        # but get_candles is easier to use.
        # Let's inspect what get_candles returns.
        
        # We need to access the raw API response to see if there's any other hint, 
        # but the log already showed it.
        
        df = historical_service.get_candles(token, exchange, interval, from_date, now, use_cache=False)
        
        if df is not None:
            return jsonify({
                'status': 'OK',
                'rows': len(df),
                'head': df.head().to_dict(orient='records'),
                'tail': df.tail().to_dict(orient='records')
            })
        else:
            return jsonify({
                'status': 'EMPTY', 
                'details': 'Historical service returned None (check logs)'
            })
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/user-profile', methods=['GET'])
def get_user_profile():
    """Get logged-in user profile from Angel One"""
    try:
        inst = angel_auth.get_instance()
        if inst:
            profile = inst.getProfile(angel_auth.auth_data.get('refreshToken'))
            api_logger.log_angel_api_call('getProfile', {}, profile)
            if profile and profile.get('status'):
                return jsonify({
                    'success': True,
                    'user': profile.get('data', {})
                })
        return jsonify({'success': False, 'message': 'Not logged in'}), 401
    except Exception as e:
        logger.error(f"Profile fetch error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/login', methods=['POST'])
def login():
    print("DEBUG: /login endpoint hit!", file=sys.stdout, flush=True)
    logger.info("=" * 70)
    logger.info("🔐 LOGIN REQUEST RECEIVED")
    logger.info("=" * 70)
    
    success, message = angel_auth.login()
    
    logger.info(f"📤 LOGIN RESPONSE:")
    logger.info(f"   Success: {success}")
    logger.info(f"   Message: {message}")
    
    if success:
        logger.info(f"   JWT Token: {angel_auth.auth_data.get('jwtToken', 'N/A')[:50]}...")
        logger.info(f"   Client Code: {angel_auth.auth_data.get('clientcode', 'N/A')}")
        logger.info(f"   User Name: {angel_auth.auth_data.get('name', 'N/A')}")
    
    api_logger.log_api_call('/login', 'POST', {}, {'success': success, 'message': message}, 200 if success else 401)
    
    if success:
        # Start WebSocket Service in Background
        if not ws_price_service.running:
             logger.info("🔌 Starting WebSocket Service after Login...")
             threading.Thread(target=ws_price_service.start, daemon=True).start()

        # Start Live Trading Engine in Background if not running
        if not live_engine.running:
            logger.info("🤖 Starting Live Trading Engine after Login...")
            t = threading.Thread(target=live_engine.start, daemon=True)
            t.start()
            
        # Trigger Instrument Download in Background
        def auto_update():
            from token_manager import download_and_update_instruments
            logger.info("📥 Auto-updating instruments after login...")
            download_and_update_instruments(app)
            # Clear resolver cache after update
            instrument_resolver.clear_cache()
            
            # Subscribe to VIX after instruments are ready and WS is connected
            logger.info("📊 Subscribing to VIX service...")
            if vix_service:
                vix_service.subscribe_to_vix()
            
        threading.Thread(target=auto_update, daemon=True).start()
        
        # Start Server Heartbeat Thread (To keep Frontend "Online" during weekends)
        def heartbeat_loop():
            logger.info("💓 Server Heartbeat started")
            while True:
                try:
                    socketio.emit('server_heartbeat', {'status': 'OK', 'timestamp': time.time()})
                    time.sleep(5)
                except Exception as e:
                    logger.error(f"Heartbeat failed: {e}")
                    time.sleep(5)
                    
        # Only start if not already running (using a simple flag or check)
        # For simplicity in this context, we'll let it run. In production, prevent duplicates.
        if not hasattr(app, 'heartbeat_started'):
            threading.Thread(target=heartbeat_loop, daemon=True).start()
            app.heartbeat_started = True
        
        logger.info("=" * 70)
        logger.info("✅ LOGIN SUCCESSFUL - All services starting")
        logger.info("=" * 70)
            
        return jsonify({'success': True, 'message': message})
    
    logger.info("=" * 70)
    logger.info("❌ LOGIN FAILED")
    logger.info("=" * 70)
    return jsonify({'success': False, 'message': message}), 401

@app.route('/backtest', methods=['POST'])
def run_backtest():
    data = request.json
    start_date = data.get('start_date')
    end_date = data.get('end_date')
    symbol = data.get('symbol', 'NIFTY')
    
    # Create backtest-specific log entry
    backtest_log = {
        'timestamp': datetime.now().isoformat(),
        'request': data,
        'steps': []
    }
    
    logger.info(f"Backtest Request: {symbol} from {start_date} to {end_date}")
    backtest_log['steps'].append(f"Request received: {symbol} from {start_date} to {end_date}")
    
    # Resolve Futures Token for Backtest
    from token_manager import get_current_futures_token
    
    token = None
    token_info = None
    try:
        t_obj, t_info = get_current_futures_token(symbol, datetime.strptime(end_date, "%Y-%m-%d").date())
        token = t_obj
        token_info = t_info
        logger.info(f"Found Futures Token: {token} for {symbol}")
        backtest_log['steps'].append(f"Futures token found: {token}")
        if t_info:
            backtest_log['token_details'] = {
                'token': token,
                'name': t_info.name if hasattr(t_info, 'name') else None,
                'expiry': str(t_info.expiry) if hasattr(t_info, 'expiry') else None
            }
    except Exception as e:
        logger.error(f"Futures token lookup failed: {e}")
        backtest_log['steps'].append(f"Token lookup error: {str(e)}")
        
    exchange = 'NFO' # Default for Futures
    
    if not token and symbol in app.config['INSTRUMENTS']:
         token = app.config['INSTRUMENTS'][symbol]['token']
         exchange = app.config['INSTRUMENTS'][symbol]['exchange']
         logger.warning(f"Using fallback Index token: {token} ({exchange})")
         backtest_log['steps'].append(f"Using fallback Index token: {token} ({exchange})")
    
    if token:
        logger.info(f"Running backtest with token {token} on {exchange}...")
        backtest_log['steps'].append(f"Starting backtest execution...")
        
        trades = backtest_engine.run_daily_backtest(symbol, token, start_date, end_date, exchange=exchange)
        
        logger.info(f"Backtest completed. Trades found: {len(trades)}")
        backtest_log['steps'].append(f"Backtest completed. Trades: {len(trades)}")
        backtest_log['trades'] = trades
        
        # Add detailed execution log from backtest engine
        backtest_log['detailed_execution'] = backtest_engine.detailed_log
        
        response = {'trades': trades, 'symbol': symbol, 'token': str(token), 'count': len(trades)}
        
        # Write comprehensive log to backtest-specific log file
        with open('backtest_response.log', 'a') as f:
            import json
            f.write('='*100 + '\n')
            f.write(f'BACKTEST RUN: {datetime.now().isoformat()}\n')
            f.write('='*100 + '\n')
            f.write(json.dumps(backtest_log, indent=2, default=str) + '\n')
            f.write('='*100 + '\n\n')
        
        api_logger.log_api_call('/backtest', 'POST', data, response, 200)
        return jsonify(response)
    
    error_response = {'error': 'Invalid Symbol or Token Not Found', 'symbol': symbol}
    backtest_log['error'] = error_response
    
    # Write error to backtest log
    with open('backtest_response.log', 'a') as f:
        import json
        f.write(json.dumps(backtest_log, indent=2, default=str) + '\n' + '='*80 + '\n')
    
    api_logger.log_api_call('/backtest', 'POST', data, error_response, 400)
    return jsonify(error_response), 400

@app.route('/set-mode', methods=['POST'])
def set_mode():
    data = request.json
    mode = data.get('mode', 'PAPER')
    execution_manager.set_mode(mode)
    return jsonify({'success': True, 'mode': mode})

@app.route('/trades', methods=['GET'])
def get_trades():
    try:
        date_filter = request.args.get('date') # YYYY-MM-DD
        
        # Use simple date validation
        try:
            if date_filter:
                target_date = datetime.strptime(date_filter, "%Y-%m-%d").date()
            else:
                target_date = None
        except ValueError:
            target_date = None

        # Query TradeInfo with optional join on InstrumentMaster for details
        # We use outerjoin because historical tokens might missing from master if cleaned up
        query = db.session.query(TradeInfo, InstrumentMaster).outerjoin(
            InstrumentMaster, 
            TradeInfo.instrument_token == InstrumentMaster.token
        )
        
        if target_date:
            query = query.filter(TradeInfo.date == target_date)
            
        # Order by latest first
        trades_data = query.order_by(TradeInfo.timestamp.desc()).all()
        
        result = []
        for trade, instrument in trades_data:
            # Parse stats
            pnl_pct = 0
            if trade.entry_price and trade.entry_price > 0 and trade.exit_price:
                pnl_pct = ((trade.exit_price - trade.entry_price) / trade.entry_price) * 100
                
            # Resolve details from InstrumentMaster if available, else try to parse or default
            strike = instrument.strike if instrument else None
            option_type = instrument.instrument_type if instrument else None
            expiry = instrument.expiry.isoformat() if (instrument and instrument.expiry) else None
            
            # Fallback parsing from trading_symbol if InstrumentMaster lookup failed
            if not strike and trade.trading_symbol:
                # Basic inference: Last 2 chars are usually CE/PE
                if trade.trading_symbol.endswith('CE'):
                    option_type = 'CE'
                elif trade.trading_symbol.endswith('PE'):
                    option_type = 'PE'
            
            # === LIVE P&L UPDATE FOR OPEN TRADES ===
            current_ltp = trade.exit_price if trade.exit_price else 0.0
            live_pnl = trade.pnl if trade.pnl is not None else 0.0
            status = trade.status
            
            if trade.status == 'OPEN' and 'live_engine' in globals():
                try:
                    # Fetch real-time price from websocket service
                    ltp = live_engine.ws_price_service.get_price(trade.instrument_token)
                    if ltp and ltp > 0:
                        current_ltp = ltp
                        live_pnl = (ltp - trade.entry_price) * trade.quantity
                        if trade.entry_price > 0:
                            pnl_pct = ((ltp - trade.entry_price) / trade.entry_price) * 100
                except Exception as e:
                    # Log but continue (don't break report just for one price fail)
                    # logger.debug(f"Live price fetch failed for {trade.trading_symbol}: {e}") 
                    pass

            result.append({
                # Real DB fields
                'id': trade.id,
                'date': trade.date.isoformat() if trade.date else None,
                'time': trade.timestamp.isoformat() if trade.timestamp else None,
                'trading_symbol': trade.trading_symbol,
                'symbol': trade.symbol,
                'entry_price': trade.entry_price,
                'exit_price': current_ltp,  # Show current LTP as exit price for open trades
                'current_ltp': current_ltp, # Explicit field
                'pnl': live_pnl,            # Show live PnL
                'live_pnl': live_pnl,       # Explicit field
                'pnl_pct': round(pnl_pct, 2),
                'quantity': trade.quantity,
                'status': status,
                
                # Enriched fields
                'option_type': option_type,
                'strike': strike,
                'expiry': expiry,
                'lot_size': instrument.lot_size if instrument else 0, # Added for Lot calculation
                'reasons': trade.exit_reason or trade.entry_reason or 'N/A',
                
                # Compatibility fields (keeping for frontend safety)
                'side': trade.side,
                'entry': trade.entry_price,
                'exit': trade.exit_price,
                'entry_time': trade.timestamp.strftime('%H:%M:%S') if trade.timestamp else 'N/A',
                'exit_time': trade.exit_time.strftime('%H:%M:%S') if trade.exit_time else 'N/A',
                'reason': trade.exit_reason or trade.entry_reason or 'N/A'
            })
            
        return jsonify({'trades': result, 'count': len(result)})
        
    except Exception as e:
        logger.error(f"Error fetching trades: {e}", exc_info=True)
        return jsonify({'status': 'ERROR', 'error': str(e)}), 500

@app.route('/download-report', methods=['GET'])
def download_report():
    """Download trade report as CSV"""
    import csv
    import io
    from flask import make_response
    
    date_filter = request.args.get('date')  # YYYY-MM-DD
    
    query = TradeInfo.query
    if date_filter:
        try:
            target_date = datetime.strptime(date_filter, "%Y-%m-%d").date()
            query = query.filter(TradeInfo.date == target_date)
        except ValueError:
            return jsonify({'error': 'Invalid date format'}), 400
    
    trades = query.order_by(TradeInfo.timestamp.desc()).all()
    
    # Create CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow([
        'Date', 'Entry Time', 'Exit Time', 'Symbol', 'Trading Symbol', 
        'Side', 'Quantity', 'Entry Price', 'Exit Price', 'P&L', 'P&L %',
        'Stop Loss', 'Target', 'Status', 'Entry Reason', 'Exit Reason'
    ])
    
    # Write data
    for t in trades:
        entry_time = t.timestamp.strftime('%H:%M:%S') if t.timestamp else 'N/A'
        exit_time = 'N/A'
        if t.exit_reason and t.timestamp:
            exit_time = t.timestamp.strftime('%H:%M:%S')
        
        pnl_pct = 0
        if t.entry_price and t.exit_price and t.entry_price > 0:
            pnl_pct = ((t.exit_price - t.entry_price) / t.entry_price) * 100
        
        writer.writerow([
            t.date.isoformat() if t.date else '',
            entry_time,
            exit_time,
            t.symbol or '',
            t.trading_symbol or '',
            t.side or '',
            t.quantity or 0,
            t.entry_price or 0,
            t.exit_price or 0,
            t.pnl or 0,
            round(pnl_pct, 2),
            t.stop_loss or 0,
            t.target or 0,
            t.status or '',
            t.entry_reason or '',
            t.exit_reason or ''
        ])
    
    # Create response
    output.seek(0)
    response = make_response(output.getvalue())
    response.headers['Content-Type'] = 'text/csv'
    response.headers['Content-Disposition'] = f'attachment; filename=trade_report_{date_filter or "all"}.csv'
    
    return response

# -------------------------------------------------------------------
# INITIALIZATION
# -------------------------------------------------------------------

@app.route('/download-tokens', methods=['POST'])
def update_tokens():
    from token_manager import download_and_update_instruments
    success, msg = download_and_update_instruments(app)
    # Clear resolver cache strictly after update
    instrument_resolver.clear_cache()
    return jsonify({'success': success, 'message': msg})

@socketio.on('connect')
def handle_connect():
    logger.info(f"✅ Client Connected to WebSocket - SID: {request.sid}")
    emit('status', {'msg': 'Connected'})
    
    # Send all cached prices immediately
    cached_prices = ws_price_service.get_all_prices()
    for token, details in cached_prices.items():
        emit('price_update', {
            'token': token,
            'symbol': details['symbol'],
            'price': details['price'],
            'type': ws_price_service._get_instrument_type(token)
        })

@socketio.on('disconnect')
def handle_disconnect():
    logger.info(f"❌ Client Disconnected from WebSocket - SID: {request.sid}")

@app.route('/test-emit', methods=['GET'])
def test_emit():
    """Manually trigger a test price emission"""
    try:
        socketio.emit('price_update', {'symbol': 'NIFTY_FUT', 'price': 99999.99, 'type': 'FUTURES'})
        logger.info("Test emissions sent")
        return jsonify({'success': True, 'message': 'Test prices emitted'})
    except Exception as e:
        logger.error(f"Test emit failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/ws-debug', methods=['GET'])
def ws_debug():
    return jsonify({
        'connected': ws_price_service.is_connected(),
        'subscribed_tokens': list(ws_price_service.subscribed_tokens),
        'futures': ws_price_service.futures_tokens,
        'atm': ws_price_service.atm_option_tokens,
        'active': list(ws_price_service.active_trade_tokens),
        'prices_count': len(ws_price_service.prices)
    })

@app.route('/ws-logs', methods=['GET'])
def get_ws_logs():
    """Retrieve the last 100 lines of the websocket_request.log"""
    try:
        log_path = "websocket_request.log"
        if not os.path.exists(log_path):
            return jsonify({'logs': 'Log file not found'})
            
        with open(log_path, 'r') as f:
            lines = f.readlines()
            return jsonify({'logs': "".join(lines[-100:])})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/rate-limiter-stats', methods=['GET'])
def get_rate_limiter_stats():
    """Get rate limiter statistics to monitor API usage"""
    try:
        from rate_limiter import historical_data_limiter, market_data_limiter, order_api_limiter
        
        return jsonify({
            'status': 'OK',
            'historical_data': historical_data_limiter.get_stats(),
            'market_data': market_data_limiter.get_stats(),
            'order_api': order_api_limiter.get_stats(),
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'status': 'ERROR', 'error': str(e)}), 500

@app.route('/analytics', methods=['GET'])
def get_analytics():
    """Get comprehensive analytics data from MySQL"""
    try:
        start_date = request.args.get('start')
        end_date = request.args.get('end')
        
        if not mysql_db:
            return jsonify({
                'status': 'ERROR',
                'error': 'MySQL not configured. Please set up MySQL database for analytics.'
            }), 503
        
        # Parse dates
        try:
            start = datetime.strptime(start_date, '%Y-%m-%d').date() if start_date else date.today()
            end = datetime.strptime(end_date, '%Y-%m-%d').date() if end_date else date.today()
        except ValueError:
            return jsonify({'status': 'ERROR', 'error': 'Invalid date format'}), 400
        
        # Get trade analysis for the end date
        analysis = mysql_db.get_trade_analysis(end)
        
        # Get missed opportunities
        missed = mysql_db.get_missed_opportunities(start, end)
        
        # Get signal effectiveness
        days_diff = (end - start).days + 1
        signals = mysql_db.get_signal_effectiveness(days_diff)
        
        # Get daily trades for the end date
        trades = mysql_db.get_daily_trades(end)
        
        return jsonify({
            'status': 'OK',
            'analysis': analysis or {},
            'missed_opportunities': missed or [],
            'signal_effectiveness': signals or [],
            'trades': trades or [],
            'date_range': {
                'start': start.isoformat(),
                'end': end.isoformat()
            }
        })
        
    except Exception as e:
        logger.error(f"Analytics error: {e}", exc_info=True)
        return jsonify({'status': 'ERROR', 'error': str(e)}), 500

if __name__ == '__main__':
    # Ensure tables exist
    with app.app_context():
        db.create_all()
    
    # AUTO-START logic: Try to load existing session (created by run_system.bat -> perform_login.py)
    logger.info("=" * 70)
    logger.info("🚀 Backend Starting... Checking for Pre-Existing Session...")
    
    try:
        # Check if we can login via cache immediately
        success, msg = angel_auth.login()
        if success:
            logger.info(f"✅ Auto-Login Successful: {msg}")
            
            # Start WebSocket
            if not ws_price_service.running:
                logger.info("🔌 Starting WebSocket Service...")
                threading.Thread(target=ws_price_service.start, daemon=True).start()
                
            # Start Live Engine
            if not live_engine.running:
                logger.info("🚀 Starting Live Trading Engine...")
                threading.Thread(target=live_engine.start, daemon=True).start()
        else:
            logger.warning("⚠️ No valid session found on startup. Services will NOT start automatically.")
            logger.warning("   Please ensure run_system.bat executed perform_login.py successfully.")
            
    except Exception as e:
        logger.error(f"❌ Startup Auto-Login Failed: {e}")

    logger.info("=" * 70)
    
    # === START FLASK APP ===
    logger.info("🚀 Application Starting on port 5000...")
    socketio.run(app, host='0.0.0.0', port=5000, allow_unsafe_werkzeug=True)

