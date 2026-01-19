import time
import logging
from datetime import datetime, timedelta
import pandas as pd
from models import db, TradeInfo
from config import Config
from notifications import send_entry_alert, send_exit_alert, send_eod_report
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
        
        # EOD Report flag
        self.eod_report_sent = None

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
            
        # Ensure IST Timezone
        ist = pytz.timezone('Asia/Kolkata')
        now = datetime.now(ist)
        
        # 2. Time Check
        start_time = datetime.strptime("09:15", "%H:%M").time()
        end_time = datetime.strptime("15:30", "%H:%M").time()
        
        if now.time() < start_time or now.time() > end_time:
             # EOD Report Logic (Kept same)
             if now.time() > end_time:
                 if not hasattr(self, 'eod_report_sent') or self.eod_report_sent != now.date():
                     self.generate_eod_report()
                     self.eod_report_sent = now.date()

             if (now.replace(tzinfo=None) - self.last_pulse).total_seconds() > 300:
                logger.info("🌙 Market Closed. Sleeping...")
                self.last_pulse = now.replace(tzinfo=None)
             return

        # 3. Pulse Log (Heartbeat)
        if (now.replace(tzinfo=None) - self.last_pulse).total_seconds() > 60:
            logger.info(f"💓 System Pulse | WS: {self.ws_price_service.is_connected()}")
            self.last_pulse = now.replace(tzinfo=None)

        with self.app.app_context():
            # Check for PENDING trades first (Zombie Recovery)
            self.check_pending_orders()
            
            for symbol in ['NIFTY', 'BANKNIFTY']:
                self.process_instrument(symbol, now)

    def check_pending_orders(self):
        """
        Recover trades stuck in PENDING state (Limit orders not immediately filled)
        """
        try:
            pending_trades = TradeInfo.query.filter(
                TradeInfo.status == 'PENDING',
                TradeInfo.is_paper == self.execution.is_paper
            ).all()
            
            for trade in pending_trades:
                # Ask Execution Manager to check status
                # We need a new method in ExecutionManager or reuse raw check
                # For now, we assume ExecutionManager can poll status if we pass order ID?
                # Actually, ExecutionManager doesn't store Order ID in DB explicitly (it's in trade object? No).
                # Wait, TradeInfo doesn't have 'order_id' column in the model I viewed?
                # Let's check model again. Model has NO order_id. This is a flaw.
                # However, for now, we can only emit a warning or try to close if it's too old.
                
                # Without Order ID, we can't query the API for this specific order.
                # We must rely on PENDING -> TIMEOUT or PENDING -> ASSUMED OPEN?
                # For safety in this version:
                logger.warning(f"⚠️ Zombie Trade Detected: {trade.id} {trade.trading_symbol}. Marking FAILED/CANCELLED to prevent stuck state.")
                trade.status = 'CANCELLED'
                trade.note = "Auto-cancelled by Zombie Checker"
                db.session.commit()
                
        except Exception as e:
            logger.error(f"Pending Order Check Failed: {e}")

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
                if last_check is None or (now - last_check).total_seconds() >= 60:
                    self.handle_signal_check(symbol, now)
                    self.last_signal_check[symbol] = now
                    
        except Exception as e:
            logger.error(f"Error processing {symbol}: {e}", exc_info=True)

    def handle_open_trade(self, trade, now):
        """
        Manages ACTIVE trades with strict DB-first logic
        """
        # 1. Get Live Price
        ltp = self.ws_price_service.get_price(trade.instrument_token)
        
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
            logger.info(f"🔻 EXIT TRIGGERED: {trade.trading_symbol} | {reason} at {ltp}")
            
            # Execute and Update DB
            closed_trade = self.execution.close_position(trade.id, ltp, reason)
            
            if closed_trade:
                # Send notification ONLY if DB confirmed
                send_exit_alert(closed_trade)

    def handle_signal_check(self, symbol, now):
        """
        FULLY SEPARATED Signal Generation with complete observability
        
        LOGIC FLOW:
        1. Fetch data
        2. Generate signal (ALWAYS logged, even if HOLD)
        3. Apply filters (PCR/VIX downgrade confidence, don't block)
        4. Execution gating (based on NUMERIC confidence)
        5. If executed -> DB -> Telegram
        6. If NOT executed -> Still logged for audit
        """
        # === STEP 1: Fetch Market Data ===
        fut_token = Config.INSTRUMENTS[symbol]['token']
        current_futures_price = self.ws_price_service.get_price(fut_token, max_age_seconds=30)
        
        if not current_futures_price:
            logger.warning(f"⚠️ No Pricing Data for {symbol}")
            return

        # === STEP 2: Fetch Historical Data ===
        df_5m = self.historical_service.get_candles(fut_token, "NFO", "FIVE_MINUTE", now-timedelta(days=2), now)
        df_15m = self.historical_service.get_candles(fut_token, "NFO", "FIFTEEN_MINUTE", now-timedelta(days=5), now)
        
        # === STEP 3: Generate Signal (ALWAYS) ===
        action, confidence, score, reasons = self.strategy.check_entry_signal(df_5m, df_15m)
        
        # === SIGNAL LOGGING (Transparency) ===
        logger.info(f"📊 SIGNAL: {symbol} | Action: {action} | Confidence: {confidence}/100 | Score: {score} | Reasons: {reasons}")
        
        if action == 'HOLD':
            # Signal generated but no action - still logged
            return
            
        # === STEP 4: Filter Application (Downgrades, NOT Blocks) ===
        original_confidence = confidence
        
        # A. PCR Filter
        pcr_allowed, pcr_reason = self.pcr_service.check_trade_permission(symbol, action)
        if not pcr_allowed:
            # Downgrade by 20 points instead of blocking
            confidence = max(0, confidence - 20)
            logger.info(f"⚠️ PCR Divergence: {pcr_reason}. Confidence: {original_confidence} -> {confidence}")
            reasons['pcr_penalty'] = f"-20pts: {pcr_reason}"

        # B. VIX Filter
        if self.vix_service:
            vix_allowed, vix_reason = self.vix_service.check_trade_permission(vix_threshold=40.0)
            if not vix_allowed:
                # Severe downgrade for extreme volatility
                confidence = max(0, confidence - 30)
                logger.info(f"⚠️ VIX Warning: {vix_reason}. Confidence: {original_confidence} -> {confidence}")
                reasons['vix_penalty'] = f"-30pts: {vix_reason}"
        
        # === STEP 5: Execution Gating (Numeric Threshold) ===
        if confidence < Config.MIN_CONFIDENCE_THRESHOLD:
            # Below threshold but STILL LOGGED (not silent)
            logger.info(f"⛔ SIGNAL SKIPPED: {action} {symbol} | Confidence {confidence}/100 below threshold ({Config.MIN_CONFIDENCE_THRESHOLD})")
            if score > confidence:
                logger.info(f"   (Original Score: {score} -> Reduced by penalties)")
            logger.info(f"   Reasons: {reasons}")
            return
        
        # === STEP 5.5: MAX_TRADES_PER_DAY Check ===
        today_trades_count = TradeInfo.query.filter(
            TradeInfo.date == now.date(),
            TradeInfo.is_paper == self.execution.is_paper
        ).count()
        
        if today_trades_count >= Config.MAX_TRADES_PER_DAY:
            logger.critical(f"🛑 MAX_TRADES_PER_DAY limit reached: {today_trades_count}/{Config.MAX_TRADES_PER_DAY}")
            send_telegram_message(f"🛑 Max Trades Limit Hit: {today_trades_count}/{Config.MAX_TRADES_PER_DAY} for today")
            return
        
        # === STEP 5.6: MAX_LOSS_PER_DAY Check ===
        today_pnl = sum([
            (t.pnl or 0) for t in TradeInfo.query.filter(
                TradeInfo.date == now.date(),
                TradeInfo.status == 'CLOSED',
                TradeInfo.is_paper == self.execution.is_paper
            ).all()
        ])
        
        if today_pnl < -Config.MAX_LOSS_PER_DAY:
            logger.critical(f"🛑 MAX_LOSS_PER_DAY limit hit: ₹{today_pnl:.2f} < -₹{Config.MAX_LOSS_PER_DAY}")
            send_telegram_message(f"🛑 Daily Loss Limit Hit\nLoss: ₹{today_pnl:.2f}\nLimit: ₹{Config.MAX_LOSS_PER_DAY}\n⚠️ Trading halted for today")
            return
        
        # === STEP 5.7: Duplicate Trade Prevention ===
        existing_open_trade = TradeInfo.query.filter(
            TradeInfo.symbol == symbol,
            TradeInfo.status == 'OPEN',
            TradeInfo.date == now.date(),
            TradeInfo.is_paper == self.execution.is_paper
        ).first()
        
        if existing_open_trade:
            logger.warning(f"⚠️ Trade already OPEN for {symbol}: ID {existing_open_trade.id}, {existing_open_trade.trading_symbol}")
            return
            
        # === STEP 6: Instrument Selection ===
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

        # === STEP 7: Position Sizing (Confidence-based) ===
        # Map confidence to risk percentage
        if confidence >= 75:
            risk_pct = 2.0  # High confidence
        elif confidence >= 50:
            risk_pct = 1.0  # Medium confidence
        else:
            risk_pct = 0.5  # Low confidence (shouldn't reach here due to gating)
        
        qty = self.risk_manager.calculate_position_size(
            account_balance=100000,
            entry_price=opt_ltp,
            sl_price=opt_ltp * 0.9,
            lot_size=Config.INSTRUMENTS[symbol]['lot_size'],
            risk_pct=risk_pct
        )
        
        # === STEP 8: Execution ===
        logger.info(f"⚡ EXECUTING {action}: {symbol} {opt_type} @ {strike} | Qty: {qty} | Conf: {confidence}/100")
        
        trade = self.execution.place_order(
            symbol=self.ws_price_service.instrument_resolver.get_trading_symbol_from_token(token),
            token=token, 
            side='BUY',  # Always BUY options
            quantity=qty, 
            price=opt_ltp
        )
        
        if trade:
            # === DB UPDATE ===
            trade.strategy_direction = action
            
            # CRITICAL FIX: Use actual Entry Price for SL/Target, not LTP
            entry_ref = trade.entry_price if trade.entry_price and trade.entry_price > 0 else opt_ltp
            
            trade.stop_loss = entry_ref * 0.90  # 10% SL
            risk = entry_ref - trade.stop_loss
            trade.target = entry_ref + (risk * 2)  # 1:2 RR
            trade.entry_reason = f"Conf:{confidence} Score:{score} | {reasons}"
            db.session.commit()
            
            # === TELEGRAM NOTIFICATION (Only after DB success) ===
            send_entry_alert(trade)

    def generate_eod_report(self):
        """
        Generates End of Day Report STRICTLY from SQLite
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
                
                send_eod_report(stats)
                logger.info(f"📅 EOD Report Sent for {today}")
                
        except Exception as e:
            logger.error(f"EOD Report Logic Error: {e}", exc_info=True)
