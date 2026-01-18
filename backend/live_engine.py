import time
import logging
from datetime import datetime, timedelta
import pandas as pd # Ensure pandas is imported if needed for type hints or internal logic
from models import db, TradeInfo
from config import Config
from notifications import send_telegram_message
from emergency_stop import kill_switch
from risk_manager import RiskManager
from performance_tracker import PerformanceTracker
from pcr_service import PCRService

logger = logging.getLogger(__name__)

class LiveTradingEngine:
    def __init__(self, app, angel_auth, strategy_engine, execution_manager, data_loader, ws_price_service, historical_service, vix_service=None):
        self.app = app
        self.auth = angel_auth
        self.strategy = strategy_engine
        self.execution = execution_manager
        self.loader = data_loader
        self.running = False
        self.last_signal_check = {} 
        self.last_pulse = datetime.now()
        
        # Initialize Risk Modules
        self.risk_manager = RiskManager()
        self.kill_switch = kill_switch
        self.performance_tracker = PerformanceTracker()
        self.pcr_service = PCRService(angel_auth)
        self.vix_service = vix_service
        
        # Core Services
        self.ws_price_service = ws_price_service
        self.historical_service = historical_service
        
        # Greeks Cache
        self.greeks_cache = {}
        self.greeks_cache_ttl = 60

    def start(self):
        self.running = True
        logger.info("🚀 Live Trading Engine Started")
        
        # Initial health check
        if not self.ws_price_service.is_connected():
            logger.warning("⚠️ WebSocket not connected on start. Attempting auto-connect...")
            self.ws_price_service.start()
            
        while self.running:
            try:
                self.run_cycle()
            except Exception as e:
                logger.error(f"Critical Live Cycle Error: {e}", exc_info=True)
            time.sleep(1)

    def stop(self):
        self.running = False
        logger.info("🛑 Live Trading Engine Stopped")

    def run_cycle(self):
        # 1. Kill Switch
        can_run, reason = self.kill_switch.check()
        if not can_run:
            if (datetime.now() - self.last_pulse).total_seconds() > 60:
                logger.warning(f"🛑 ENGINE PAUSED: {reason}")
                self.last_pulse = datetime.now()
            return

        now = datetime.now()
        
        # 2. Time Check
        start_time = datetime.strptime("09:15", "%H:%M").time()
        end_time = datetime.strptime("15:30", "%H:%M").time()
        
        if now.time() < start_time or now.time() > end_time:
            # Check for EOD Report trigger immediately after 15:30
            if now.time() > end_time:
                 if not hasattr(self, 'eod_report_sent') or self.eod_report_sent != now.date():
                     self.generate_eod_report()
                     self.eod_report_sent = now.date()

            if (now - self.last_pulse).total_seconds() > 300:
                logger.info("🌙 Market Closed. Sleeping...")
                self.last_pulse = now
            return

        # 3. Pulse Log (Heartbeat)
        if (now - self.last_pulse).total_seconds() > 60:
            logger.info(f"💓 System Pulse | Active Threads: {self.ws_price_service.is_connected()} | PNL Today: TBD")
            self.last_pulse = now

        with self.app.app_context():
            for symbol in ['NIFTY', 'BANKNIFTY']:
                self.process_instrument(symbol, now)

    def process_instrument(self, symbol, now):
        try:
            # Manage Open Trades
            current_trade = TradeInfo.query.filter(
                TradeInfo.symbol == symbol,
                TradeInfo.date == now.date(),
                TradeInfo.status == 'OPEN'
            ).first()

            if current_trade:
                self.handle_open_trade(current_trade, now)
            else:
                # Check for New Entry
                last_check = self.last_signal_check.get(symbol)
                # Rate limit signal checks to every 1 minute
                if last_check is None or (now - last_check).total_seconds() >= 60:
                    self.handle_signal_check(symbol, now)
                    self.last_signal_check[symbol] = now
                    
        except Exception as e:
            logger.error(f"Error processing {symbol}: {e}")

    def handle_open_trade(self, trade, now):
        # 1. Get Live Price
        ltp = self.ws_price_service.get_price(trade.instrument_token)
        
        # Fail-safe: If WS dead, try to fetch via API (not implemented here, but logic implies robust fetch)
        if not ltp:
            return

        # 2. Update Dynamic TSL
        new_tsl = self.strategy.update_trailing_sl({
            'entry': trade.entry_price,
            'sl': trade.stop_loss,
            'trailing_sl': trade.trailing_sl
        }, ltp)
        
        if new_tsl > trade.trailing_sl:
            trade.trailing_sl = new_tsl
            db.session.commit()
            # logger.info(f"📈 TSL Updated: {trade.trading_symbol} -> {new_tsl}")

        # 3. Check Exit
        position_dict = {
            'sl': trade.stop_loss,
            'target': trade.target,
            'trailing_sl': trade.trailing_sl
        }
        
        should_exit, exit_level, reason = self.strategy.check_exit_condition(
            position_dict, ltp, now
        )

        if should_exit:
            logger.info(f"🔻 EXIT TRIGGERED: {trade.trading_symbol} | Reason: {reason} at {ltp}")
            
            # Execute and Update DB
            closed_trade = self.execution.close_position(trade.id, ltp, reason)
            
            if closed_trade:
                # 🔔 Send Notification only if DB confirmed
                from notifications import send_exit_alert
                send_exit_alert(closed_trade)

    def handle_signal_check(self, symbol, now):
        # 1. Fetch Market Data
        fut_token = Config.INSTRUMENTS[symbol]['token']
        # Allow slightly older data (30s) to prevent "silence"
        current_futures_price = self.ws_price_service.get_price(fut_token, max_age_seconds=30)
        
        if not current_futures_price:
            logger.warning(f"⚠️ No Pricing Data for {symbol}")
            return

        # 2. Fetch Historical Data
        # We need historical data to produce a signal.
        df_5m = self.historical_service.get_candles(fut_token, "NFO", "FIVE_MINUTE", now-timedelta(days=2), now)
        df_15m = self.historical_service.get_candles(fut_token, "NFO", "FIFTEEN_MINUTE", now-timedelta(days=5), now)
        
        # 3. Strategy Analysis
        # check_entry_signal now returns (Action, Confidence, Score, Reasons)
        # It handles None/Empty internally and returns HOLD
        action, confidence, score, reasons = self.strategy.check_entry_signal(df_5m, df_15m)
        
        # Log Logic (Transparency)
        if action != 'HOLD':
            logger.info(f"🧐 Signal Eval {symbol}: {action} ({confidence}) | Score: {score} | Reasons: {reasons}")
        
        if action == 'HOLD':
            return
            
        # 4. Confirmation Filters (Inflence Confidence, Don't Block unless Critical)
        
        # A. PCR
        pcr_allowed, pcr_reason = self.pcr_service.check_trade_permission(symbol, action)
        if not pcr_allowed:
            # Downgrade confidence instead of blocking, unless completely opposed
            if confidence == 'HIGH': confidence = 'MEDIUM'
            elif confidence == 'MEDIUM': confidence = 'LOW'
            logger.info(f"⚠️ PCR Divergence: {pcr_reason}. Confidence downgraded to {confidence}")
            reasons['pcr_warning'] = pcr_reason

        # B. VIX
        if self.vix_service:
            vix_allowed, vix_reason = self.vix_service.check_trade_permission(vix_threshold=40.0)
            if not vix_allowed:
                # VIX > 40 is dangerous. Downgrade heavily.
                confidence = 'LOW'
                reasons['vix_warning'] = vix_reason
        
        # 5. Execution Gating
        if confidence == 'LOW':
            # We strictly do not trade LOW confidence signals in this version
            logger.info(f"⛔ Signal Ignored (Low Confidence): {action} {symbol} | Score: {score}")
            return
            
        # 6. Instrument Selection
        expiry = self.ws_price_service.instrument_resolver.get_current_expiry(symbol)
        strike = self.strategy.get_atm_strike(current_futures_price, Config.INSTRUMENTS[symbol]['strike_step'])
        opt_type = 'CE' if action == 'BUY' else 'PE'
        
        token = self.ws_price_service.instrument_resolver.get_option_token(symbol, expiry, strike, opt_type)
        if not token:
            logger.error(f"❌ Token Resolution Failed: {symbol} {expiry} {strike} {opt_type}")
            return
            
        opt_ltp = self.ws_price_service.get_price(token)
        if not opt_ltp:
            logger.warning(f"⚠️ Option Price Unavailable: {token}")
            return

        # 7. Position Sizing (Risk Management)
        # Adjust risk based on confidence
        risk_pct = 2.0 if confidence == 'HIGH' else 1.0
        
        qty = self.risk_manager.calculate_position_size(
            account_balance=100000, # TODO: fetch real balance
            entry_price=opt_ltp,
            sl_price=opt_ltp * 0.9, # Provisional SL for sizing
            lot_size=Config.INSTRUMENTS[symbol]['lot_size'],
            risk_pct=risk_pct
        )
        
        # 8. Execution
        logger.info(f"⚡ EXECUTING {action}: {symbol} {opt_type} | Qty: {qty} | Conf: {confidence}")
        
        trade = self.execution.place_order(
            symbol=self.ws_price_service.instrument_resolver.get_trading_symbol_from_token(token),
            token=token, 
            side='BUY', # Always BUY options
            quantity=qty, 
            price=opt_ltp
        )
        
        if trade:
            # Set Strategy Properties
            trade.strategy_direction = action
            trade.stop_loss = opt_ltp * 0.90 # 10% SL
            risk = opt_ltp - trade.stop_loss
            trade.target = opt_ltp + (risk * 2) # 1:2 Risk Reward
            trade.entry_reason = f"Score: {score} | {reasons}"
            db.session.commit()
            
            # 🔔 Send Notification only if DB confirmed
            from notifications import send_entry_alert
            send_entry_alert(trade)

    def generate_eod_report(self):
        """
        Generates and sends End of Day Report from DB.
        """
        try:
            with self.app.app_context():
                today = datetime.now().date()
                trades = TradeInfo.query.filter(TradeInfo.date == today).all()
                
                if not trades:
                    logger.info("No trades today. Skipping EOD report.")
                    return

                stats = {
                    'date': today.strftime("%Y-%m-%d"),
                    'total_trades': len(trades),
                    'wins': sum(1 for t in trades if (t.pnl or 0) > 0),
                    'losses': sum(1 for t in trades if (t.pnl or 0) <= 0),
                    'net_pnl': sum((t.pnl or 0) for t in trades),
                    'max_profit': max([(t.pnl or 0) for t in trades], default=0),
                    'max_loss': min([(t.pnl or 0) for t in trades], default=0)
                }
                
                if stats['total_trades'] > 0:
                    stats['win_rate'] = round((stats['wins'] / stats['total_trades']) * 100, 1)
                else:
                    stats['win_rate'] = 0
                
                from notifications import send_eod_report
                send_eod_report(stats)
                logger.info(f"📅 EOD Report Sent for {today}")
                
        except Exception as e:
            logger.error(f"EOD Report Logic Error: {e}", exc_info=True)

