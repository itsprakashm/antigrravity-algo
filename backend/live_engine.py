import time
import logging
import requests
from datetime import datetime, timedelta
import pandas as pd
from models import db, InstrumentMaster, TradeInfo
from config import Config
from notifications import send_telegram_message
from emergency_stop import kill_switch
from risk_manager import RiskManager
from correlation_analyzer import CorrelationAnalyzer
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
        self.last_signal_check = {} # { 'NIFTY': datetime }
        
        # Initialize Risk Modules
        self.risk_manager = RiskManager()
        self.kill_switch = kill_switch
        self.correlation_analyzer = CorrelationAnalyzer()
        self.performance_tracker = PerformanceTracker()
        self.pcr_service = PCRService(angel_auth)
        self.vix_service = vix_service  # Can be None initially, set later
        
        # Core Services
        self.ws_price_service = ws_price_service
        self.historical_service = historical_service
        
        # Greeks Cache
        self.greeks_cache = {}
        self.greeks_cache_ttl = 60
        
        self._init_market_state()

    def _init_market_state(self):
        self.market_state = {} 
        for sym in ['NIFTY', 'BANKNIFTY']: 
             self.market_state[sym] = {'adx': 0, 'trend_strength': 'WEAK', 'regime': 'UNKNOWN', 'timestamp': None}

    def start(self):
        self.running = True
        logger.info("🚀 Live Trading Engine Started")
        while self.running:
            try:
                self.run_cycle()
            except Exception as e:
                logger.error(f"Critical Live Cycle Error: {e}", exc_info=True)
            time.sleep(1)

    def stop(self):
        self.running = False
        
    def run_cycle(self):
        can_run, reason = self.kill_switch.check()
        if not can_run:
            if self.running:
                logger.critical(f"🛑 ENGINE PAUSED: {reason}")
                time.sleep(5)
            return

        now = datetime.now()
        start_time = datetime.strptime("09:15", "%H:%M").time()
        end_time = datetime.strptime("15:30", "%H:%M").time()
        
        if now.time() < start_time or now.time() > end_time:
            return

        with self.app.app_context():
            for symbol in ['NIFTY', 'BANKNIFTY']:
                self.process_instrument(symbol, now)

    def process_instrument(self, symbol, now):
        current_trade = TradeInfo.query.filter(
            TradeInfo.symbol == symbol,
            TradeInfo.date == now.date(),
            TradeInfo.status == 'OPEN'
        ).first()

        if current_trade:
            self.handle_open_trade(current_trade, now)
        else:
            last_check = self.last_signal_check.get(symbol)
            if last_check is None or (now - last_check).total_seconds() >= 60:
                self.handle_signal_check(symbol, now)
                self.last_signal_check[symbol] = now

    def handle_open_trade(self, trade, now):
        # WebSocket-based LTP update for active trades
        ltp = self.ws_price_service.get_price(trade.instrument_token)
        if ltp is None or ltp <= 0:
            return

        # 1. Check Exit Conditions
        exit_triggered = False
        exit_reason = ""

        # A. Hard Stop Loss
        if ltp <= trade.stop_loss:
            exit_triggered = True
            exit_reason = "HARD_SL"
        
        # B. Target
        elif ltp >= trade.target:
            exit_triggered = True
            exit_reason = "TARGET"
        
        # C. Trailing Stop Loss
        elif ltp <= trade.trailing_sl:
            exit_triggered = True
            exit_reason = "TRAILING_SL"

        # 2. Update Trailing Stop Loss (TSL)
        # If price moves in our favor, move TSL up (for buying options, always upward)
        # For simplicity, we use a fixed step or percentage logic
        if not exit_triggered:
            new_tsl = ltp * 0.95 # Simple 5% trailing from peak
            if new_tsl > trade.trailing_sl:
                trade.trailing_sl = new_tsl
                db.session.commit()

        # 3. Execute Exit
        if exit_triggered:
            logger.info(f"🔻 EXIT TRIGGERED: {trade.trading_symbol} | Reason: {exit_reason} at {ltp}")
            success = self.execution.close_position(trade.instrument_token, trade.quantity, ltp)
            if success:
                trade.status = 'CLOSED'
                trade.exit_price = ltp
                trade.exit_reason = exit_reason
                trade.pnl = (ltp - trade.entry_price) * trade.quantity
                db.session.commit()
                send_telegram_message(f"🔻 EXIT: {trade.trading_symbol} at {ltp} | P&L: {trade.pnl:.2f} | Reason: {exit_reason}")

    def handle_signal_check(self, symbol, now):
        # 1. Check Trading Allowed (Risk, Time)
        # (Same as before but stripped of snapshot logic)
        fut_token = Config.INSTRUMENTS[symbol]['token']
        current_futures_price = self.ws_price_service.get_price(fut_token)
        
        if not current_futures_price:
            return

        # 2. Fetch Data & Check Signal
        df_5m = self.historical_service.get_candles(fut_token, "NFO", "FIVE_MINUTE", now-timedelta(days=2), now)
        df_15m = self.historical_service.get_candles(fut_token, "NFO", "FIFTEEN_MINUTE", now-timedelta(days=5), now)
        
        if df_5m is None or df_15m is None:
            return

        signal, reasons = self.strategy.check_entry_signal(df_5m, df_15m)
        
        if not signal:
            return

        # 3. Execution Prep
        expiry = self.ws_price_service.instrument_resolver.get_current_expiry(symbol)
        strike = self.strategy.get_atm_strike(current_futures_price, Config.INSTRUMENTS[symbol]['strike_step'])
        opt_type = 'CE' if signal == 'BUY' else 'PE'
        
        # 4. Entry Scoring
        delta = self.get_option_delta(symbol, expiry, strike, opt_type) or 0.5
        total_score = reasons.get('futures_score', 0) + self.strategy.calculate_delta_score(delta)
        
        if total_score < 70:
            logger.info(f"⛔ {symbol} Signal rejected (Score {total_score} < 70)")
            return

        # 4.5. PCR Check (Fail-Safe: Continue if API unavailable)
        pcr_allowed, pcr_reason = self.pcr_service.check_trade_permission(symbol, signal)
        if not pcr_allowed:
            logger.warning(f"🚫 PCR BLOCK: {symbol} {signal} - {pcr_reason}")
            send_telegram_message(f"🚫 PCR BLOCK: {symbol} {signal}\n{pcr_reason}")
            return
        elif pcr_reason != "OK":
            # Log if PCR check was skipped due to API unavailability
            logger.info(f"ℹ️ PCR Check: {pcr_reason} - Proceeding with trade")

        # 4.6. VIX Check (Fail-Safe: Continue if VIX unavailable)
        if self.vix_service:
            vix_allowed, vix_reason = self.vix_service.check_trade_permission(vix_threshold=40.0)
            if not vix_allowed:
                logger.critical(f"🚫 VIX BLOCK: {symbol} {signal} - {vix_reason}")
                send_telegram_message(f"🚫 VIX BLOCK: {symbol} {signal}\n{vix_reason}\n⚠️ EXTREME VOLATILITY DETECTED")
                return
            elif "VIX_UNAVAILABLE" not in vix_reason:
                logger.info(f"ℹ️ VIX Check: {vix_reason}")

        # 5. Order Placement with VIX-Adjusted Position Sizing
        token = self.ws_price_service.instrument_resolver.get_option_token(symbol, expiry, strike, opt_type)
        if not token:
            return
            
        opt_ltp = self.ws_price_service.get_price(token)
        if not opt_ltp:
            return

        # Base position size
        base_qty = self.risk_manager.calculate_position_size(100000, opt_ltp, opt_ltp*0.9, Config.INSTRUMENTS[symbol]['lot_size'], 2.0)
        
        # Apply VIX multiplier (Fail-Safe: Use base_qty if VIX unavailable)
        qty = base_qty
        vix_multiplier = 1.0
        if self.vix_service:
            vix_data = self.vix_service.get_vix()
            if vix_data['status'] == 'OK':
                vix_multiplier = self.vix_service.get_position_size_multiplier(vix_data['vix'])
                qty = int(base_qty * vix_multiplier)
                logger.info(f"📊 VIX Adjustment: VIX={vix_data['vix']:.2f} ({vix_data['regime']}) | Size: {base_qty} → {qty} ({vix_multiplier}x)")
        
        trade = self.execution.place_order(
            symbol=self.ws_price_service.instrument_resolver.get_trading_symbol_from_token(token),
            token=token, side='BUY', quantity=qty, price=opt_ltp
        )
        
        if trade:
            trade.strategy_direction = signal
            
            # VIX-Adjusted SL/Target (Fail-Safe: Use standard if VIX unavailable)
            sl_multiplier = 1.0
            target_multiplier = 1.0
            if self.vix_service and vix_data['status'] == 'OK':
                adjustments = self.vix_service.get_sl_target_adjustment(vix_data['vix'])
                sl_multiplier = adjustments['sl_multiplier']
                target_multiplier = adjustments['target_multiplier']
                logger.info(f"📊 VIX SL/Target Adjust: SL {sl_multiplier}x, Target {target_multiplier}x")
            
            trade.stop_loss = opt_ltp * (0.90 * sl_multiplier)
            risk = opt_ltp - trade.stop_loss
            trade.target = opt_ltp + (risk * 2 * target_multiplier)
            trade.entry_reason = f"FUT {current_futures_price} | Score:{total_score} | VIX:{vix_multiplier}x"
            db.session.commit()
            send_telegram_message(f"✅ {signal} TRADE PLACED: {trade.trading_symbol} at {opt_ltp}\nQty: {qty} (VIX Mult: {vix_multiplier}x)")

    def get_option_delta(self, symbol, expiry_date, target_strike=None, option_type=None):
        try:
            now = datetime.now()
            expiry_str = expiry_date.strftime("%d%b%Y").upper()
            cache_key = f"{symbol}:{expiry_str}"
            
            if cache_key in self.greeks_cache:
                cached = self.greeks_cache[cache_key]
                if (now - cached['timestamp']).total_seconds() < self.greeks_cache_ttl:
                    greeks_list = cached['data']
                    for g in greeks_list:
                        if float(g.get('strikePrice', 0)) == float(target_strike) and g.get('optionType') == option_type:
                            return float(g.get('delta', 0.5))
            
            # Fetch fresh
            inst = self.auth.get_instance()
            if not inst: return 0.5
            
            resp = inst.getOptionGreek(symbol, expiry_str)
            if resp and resp.get('status'):
                greeks = resp.get('data', [])
                self.greeks_cache[cache_key] = {'data': greeks, 'timestamp': now}
                for g in greeks:
                    if float(g.get('strikePrice', 0)) == float(target_strike) and g.get('optionType') == option_type:
                        return float(g.get('delta', 0.5))
            return 0.5
        except:
            return 0.5
