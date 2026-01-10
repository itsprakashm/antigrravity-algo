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

logger = logging.getLogger(__name__)

class LiveTradingEngine:
    def __init__(self, app, angel_auth, strategy_engine, execution_manager, data_loader, ws_price_service, historical_service):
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
        
        # Initialize default state for both instruments
        self.signals = {}
        # Initialize default state for snapshots (Signal Explanation)
        self.snapshot_history = {}
        self.latest_snapshot = {}
        
        self.ws_price_service = ws_price_service
        self.historical_service = historical_service
        
        # Greeks Cache (1 req/sec limit, no minute/hour limit)
        self.greeks_cache = {}  # {f"{symbol}:{expiry}": {'data': list, 'timestamp': datetime}}
        self.greeks_cache_ttl = 60  # 1 minute (Greeks don't change rapidly)
        
        for loop_sym in ['NIFTY', 'BANKNIFTY']:
            self.signals[loop_sym] = {
                'direction': 'NONE',
                'source': 'Supertrend + RSI + Volume',
                'timestamp': None,
                'details': {},
                'targets': {'current': 0, 'pivot': 0, 'r1': 0, 's1': 0, 'r2': 0, 's2': 0}
            }
            
            initial_snap = {
                "timestamp": None,
                "instrument": loop_sym,
                "marketRegime": "WAITING",
                "finalDecision": {"signal": "NO_TRADE", "allowed": False, "reason": "Initializing..."},
                "rules": []
            }
            self.snapshot_history[loop_sym] = [initial_snap]
            self.latest_snapshot[loop_sym] = initial_snap
        
        self._init_market_state()

    def get_signal_state(self):
        return self.signals

    def _init_market_state(self):
        self.market_state = {} 
        for sym in ['NIFTY', 'BANKNIFTY']: 
             self.market_state[sym] = {'adx': 0, 'trend_strength': 'WEAK', 'regime': 'UNKNOWN', 'timestamp': None}

    def get_latest_snapshot(self, symbol):
        return self.latest_snapshot.get(symbol, {})
        
    def get_snapshot_history(self, symbol):
        """Returns last 50 snapshots for historical review"""
        return self.snapshot_history.get(symbol, [])

    def _generate_decision_snapshot(self, symbol, now, signal, reasons, total_score=0, delta_score=0, delta_val=0):
        """
        Generates standard Decision Snapshot structure.
        """
        snapshot = {
            "timestamp": now.isoformat(),
            "instrument": symbol,
            "marketRegime": reasons.get('market_regime', {}).get('status', 'UNKNOWN'),
            "finalDecision": {
                "signal": signal if signal else "NO_TRADE",
                "allowed": True if signal else False,
                "reason": "Entry criteria met" if signal else "Conditions failed"
            },
            "rules": []
        }
        
        # 1. Time Filter (Implicit in handle_signal_check)
        # If we reached here without returning early, Time is likely PASS unless explicitly flagged
        cutoff = datetime.strptime("14:30", "%H:%M").time()
        time_status = "PASS" if now.time() <= cutoff else "FAIL"
        snapshot['rules'].append({
            "name": "Time Filter", 
            "currentValue": now.strftime("%H:%M"),
            "required": "Before 14:30",
            "status": time_status
        })

        # 2. Market Regime
        regime = reasons.get('market_regime', {})
        snapshot['rules'].append({
            "name": "Market Regime",
            "currentValue": regime.get('status', 'N/A'),
            "required": "TRENDING",
            "status": "PASS" if regime.get('status') == 'TRENDING' else "FAIL"
        })
        
        # 3. Supertrend Alignment
        trend = reasons.get('trend_alignment', {})
        st_status = trend.get('status', 'N/A')
        snapshot['rules'].append({
            "name": "Supertrend Alignment (5m/15m)",
            "currentValue": f"5m:{trend.get('5m','-')} | 15m:{trend.get('15m','-')}",
            "required": "MATCH",
            "status": st_status
        })
        
        # 4. Volume
        vol = reasons.get('volume_expansion', {})
        snapshot['rules'].append({
            "name": "Volume Spike",
            "currentValue": f"{vol.get('volume',0):.0f} (vs {vol.get('vol_sma',0):.0f})",
            "required": "> SMA",
            "status": vol.get('status', 'N/A')
        })
        
        # 5. RSI
        rsi = reasons.get('rsi_filter', {})
        snapshot['rules'].append({
            "name": "RSI Filter",
            "currentValue": f"{rsi.get('rsi',0):.2f}",
            "required": "30-70",
            "status": rsi.get('status', 'N/A')
        })
        
        # 6. Entry Score
        breakdown = reasons.get('score_breakdown', {})
        snapshot['rules'].append({
            "name": "Entry Score (>70)",
            "currentValue": f"{total_score} (Fut:{breakdown.get('total',0)-delta_score} + D:{delta_score})",
            "required": "Score >= 70",
            "status": "PASS" if total_score >= 70 else "FAIL"
        })
        
        # Update Rejection Reason if needed
        if not signal:
            # Find first FAIL
            failed_rules = [r['name'] for r in snapshot['rules'] if r['status'] == 'FAIL']
            if failed_rules:
                snapshot['finalDecision']['reason'] = f"Failed: {', '.join(failed_rules)}"
            elif reasons.get('score_breakdown'): # If score low
                 snapshot['finalDecision']['reason'] = f"Low Score: {total_score}"
            elif reasons.get('market_regime', {}).get('status') != 'TRENDING':
                 snapshot['finalDecision']['reason'] = f"Regime: {reasons.get('market_regime', {}).get('status')}"

        # STORAGE UPDATE
        self.latest_snapshot[symbol] = snapshot
        
        # Append to history (Circular Buffer - Max 50)
        hist = self.snapshot_history[symbol]
        hist.append(snapshot)
        if len(hist) > 50:
            hist.pop(0) # Remove oldest

    def start(self):
        self.running = True
        logger.info("🚀 Live Trading Engine Started")
        while self.running:
            try:
                self.run_cycle()
            except Exception as e:
                logger.error(f"Critical Live Cycle Error: {e}", exc_info=True)
            time.sleep(1) # High frequency (1s) for monitoring exits

    def stop(self):
        self.running = False
        
    def run_cycle(self):
        # 0. CHECK EMERGENCY KILL SWITCH
        can_run, reason = self.kill_switch.check()
        if not can_run:
            if self.running: # Log once
                logger.critical(f"🛑 ENGINE PAUSED: {reason}")
                time.sleep(5) # Slow down loop
            return

        now = datetime.now()
        current_time = now.time()

        
        # 1. TIME CHECK (9:15 - 15:30)
        start_time = datetime.strptime("09:15", "%H:%M").time()
        end_time = datetime.strptime("15:30", "%H:%M").time()
        
        if current_time < start_time or current_time > end_time:
            # Check for non-trading hours processing if needed (e.g. data cleanup)
            pass 
            # We continue to allow Dashboard Updates even if market is closed

        # 2. Iterate Configured Instruments
        instruments = ['NIFTY', 'BANKNIFTY'] 
        
        for symbol in instruments:
            self.process_instrument(symbol, now)
            
    def update_market_indicators(self, symbol, now):
        """
        Updates shared market state (ADX, Trend Strength) periodically.
        """
        try:
            # Fetch 15m Data for Trend Analysis
            fut_token = self.ws_price_service.instrument_resolver.get_futures_token(symbol)
            if not fut_token: return

            # Fetch 15m
            df_15m = self.historical_service.get_candles(
                token=fut_token,
                exchange="NFO",
                interval="FIFTEEN_MINUTE",
                from_date=now - timedelta(days=5),
                to_date=now
            )
            
            if df_15m is not None and not df_15m.empty:
                if len(df_15m) > 20: 
                    # Calculate ADX
                    adx_series = self.strategy.calculate_adx(df_15m)
                    current_adx = adx_series.iloc[-1]
                    
                    # Determine Strength (Simple Logic)
                    strength = 'STRONG' if current_adx > 25 else 'WEAK'
                    
                    # Update State
                    self.market_state[symbol] = {
                        'adx': current_adx,
                        'trend_strength': strength,
                        'timestamp': now
                    }
                    # logger.info(f"Updated Market State for {symbol}: ADX={current_adx:.2f} ({strength})")

        except Exception as e:
            logger.error(f"Market Indicator Update Failed ({symbol}): {e}")

    def process_instrument(self, symbol, now):
        try:
            with self.app.app_context():
                # --- POSITION MONITORING (FAST) ---
                current_trade = TradeInfo.query.filter(
                    TradeInfo.symbol == symbol,
                    TradeInfo.date == now.date(),
                    TradeInfo.status == 'OPEN'
                ).first()
                
                if current_trade:
                    self.handle_open_trade(current_trade, symbol, now)
                
                # --- SIGNAL CHECK (SLOW - Every 1 Min or on New Candle) ---
                last_check = self.last_signal_check.get(symbol)
                # Check every minute
                if not last_check or (now - last_check).total_seconds() >= 60:
                    
                    # Update Indicators (ADX) - Shared requirement
                    self.update_market_indicators(symbol, now)
                    
                    if not current_trade: 
                        # Only run full signal check logic if NO open trade
                        self.handle_signal_check(symbol, now)
                        
                    self.last_signal_check[symbol] = now
                    
        except Exception as e:
            logger.error(f"Process {symbol} Error: {e}", exc_info=True)

    def handle_open_trade(self, trade, symbol, now):
        """
        High frequency exit monitoring
        """
        # Get Current LTP from WebSocket (STRICTLY)
        opt_token = trade.instrument_token
        
        # Ensure we are subscribed (idempotent)
        self.ws_price_service.subscribe_active_trade(opt_token, trade.trading_symbol)
        
        current_opt_price = self.ws_price_service.get_price(opt_token)
        
        if current_opt_price is None or current_opt_price <= 0:
            # Wait for next tick
            return

        # 1. Update Trailing SL
        position = {
            'instrument_type': 'OPTION',  # CRITICAL: Mark as options trade
            'side': getattr(trade, 'strategy_direction', trade.side),  # Use strategy_direction for exit logic
            'entry': trade.entry_price,
            'sl': trade.stop_loss if trade.stop_loss else 0,
            'target': trade.target if trade.target else 0,
            'trailing_sl': trade.trailing_sl,
            'breakeven_triggered': getattr(trade, 'breakeven_triggered', False)
        }
        
        # Dynamic Trailing based on Market Trend
        trend_strength = self.market_state.get(symbol, {}).get('trend_strength', 'WEAK')
        
        new_sl = self.strategy.update_trailing_sl(position, current_opt_price, trend_strength)
        if new_sl and new_sl != trade.trailing_sl:
            trade.trailing_sl = new_sl
            db.session.commit()
            position['trailing_sl'] = new_sl
            
            # Persist breakeven flag if set
            if position.get('breakeven_triggered') and not getattr(trade, 'breakeven_triggered', False):
                trade.breakeven_triggered = position['breakeven_triggered']
                db.session.commit()

        # 2. Check Standard Exit Conditions (TSL, SL, Target, Time)
        # Returns: (should_exit, exit_level, last_price, reason)
        should_exit, exit_level, last_price, reason = self.strategy.check_exit_condition(
            position, current_opt_price, now
        )
        
        # 3. Check Reversal Exit (REMOVED FOR STRICT COMPLIANCE)
        # Rule: No REST API calls allowed during active trade monitoring.
        # To implement Reversal Exit, we must build candles from WebSocket ticks in-memory.
        # Since that is not yet implemented, we disable this check to prevent lagging REST calls.
        # if not should_exit: ... (Removed)
        
        # 4. Execute Exit if Triggered
        if should_exit:
            # Use exit_level for theoretical level, last_price for actual fill
            # For time exits, exit_level is None (broker determines fill)
            fill_price = exit_level if exit_level is not None else last_price
            
            logger.info(f"🚨 EXIT SIGNAL ({symbol}): {reason} at ₹{fill_price:.2f} (last: ₹{last_price:.2f})")
            
            if self.execution.close_position(trade.id, fill_price, reason):
                # Fetch updated trade to get P&L (calculated by execution manager)
                closed_trade = TradeInfo.query.get(trade.id)
                pnl = closed_trade.pnl if closed_trade and closed_trade.pnl else 0
                
                # Enhanced Telegram Exit Notification (with P&L)
                msg = (f"🔴 *TRADE EXITED*\n"
                       f"Instrument: {symbol}\n"
                       f"Symbol: `{trade.trading_symbol}`\n"
                       f"Exit Price: ₹{fill_price:.2f}\n"
                       f"Exit Reason: `{reason}`\n"
                       f"P&L: ₹{pnl:+.2f}\n"
                       f"Time: {now.strftime('%H:%M:%S')}")
                send_telegram_message(msg)

    def handle_signal_check(self, symbol, now):
        """
        Periodic Signal Generation
        """
        # Time Filter (No entry after 14:30)
        # We allow data fetching, but will block ENTRY later
        trading_allowed = True
        if now.time() > datetime.strptime("14:30", "%H:%M").time():
            trading_allowed = False
        
        logger.info(f"DEBUG: Checking Signal/Data for {symbol} (Trading: {trading_allowed})")

        # Fetch Recent Data for FUTURES
        fut_token = self.ws_price_service.instrument_resolver.get_futures_token(symbol)
        if not fut_token:
            logger.warning(f"No Futures Token found for {symbol}")
            return

        # Fetch 5m and resample to 15m
        df_5m, df_15m = self.historical_service.get_5m_and_15m_data(
            token=fut_token,
            exchange="NFO",
            days_back=5
        )
        
        if df_5m is None or df_5m.empty:
            logger.warning(f"No Live Data for {symbol} Futures")
            return
            
        # Indicators
        df_5m = self.strategy.calculate_indicators(df_5m)
        df_15m = self.strategy.calculate_indicators(df_15m)
        
        current_futures_price = df_5m['close'].iloc[-1]
        
        # Signal Generation
        signal, reasons = self.strategy.check_entry_signal(df_5m, df_15m, symbol)
        
        # --- PREPARE SNAPSHOT DATA ---
        delta = 0.5
        delta_score = 0
        total_score = reasons.get('futures_score', 0)
        
        # If signal is potentially valid (or even if not, to show score), 
        # we try to get Delta if score breakdown exists
        if 'score_breakdown' in reasons:
             # Calculate Delta Score for Snapshot Display
             try:
                # OPTIMIZATION: Only fetch Delta from API if there is a valid Signal
                # This prevents excessive API usage when no trade is imminent.
                if signal:
                    # We need expiry for delta
                    expiry = self.ws_price_service.instrument_resolver.get_current_expiry(symbol)
                    
                    # Improve Delta Accuracy for Snapshot
                    current_futures = df_5m.iloc[-1]['close']
                    strike = self.strategy.get_atm_strike(current_futures, Config.INSTRUMENTS[symbol]['strike_step'])
                    
                    # Infer Option Type from Trend (Assume entry direction matches trend)
                    trend_dir = reasons.get('trend_alignment', {}).get('5m', 'BULL') 
                    opt_type = 'CE' if trend_dir == 'BULL' else 'PE'
                    
                    d_val = self.get_option_delta(symbol, expiry, strike, opt_type)
                    delta = d_val if d_val else 0.5
                else:
                    # Default Delta Visualization for No-Signal State (No API Call)
                    delta = 0.5
                    
                delta_score = self.strategy.calculate_delta_score(delta)
                total_score = reasons.get('futures_score', 0) + delta_score
             except Exception as e: 
                pass

        # Generate Snapshot for UI
        self._generate_decision_snapshot(symbol, now, signal, reasons, total_score, delta_score, delta)

        # UPDATE CURRENT SIGNAL STATE (for Dashboard)
        if not signal:
             # Capture why it failed (most likely condition)
             pass


        # PIPELINE: PIVOT POINTS (Real Support/Resistance)
        # Fetch Daily Data for Pivot Calculation
        try:
            # We take data from -5 days to 0 days to get previous completed sessions
            df_daily = self.historical_service.get_candles(
                token=fut_token,
                exchange="NFO",
                interval="ONE_DAY",
                from_date=now - timedelta(days=5),
                to_date=now
            )
            
            pivots = {'pp': 0, 'r1': 0, 's1': 0, 'r2': 0, 's2': 0}
            if df_daily is not None and len(df_daily) > 1:
                # Previous day candle (last completed candle excluding today if market is open)
                previous_candle = df_daily.iloc[-2]
                
                pivots = self.strategy.calculate_pivot_points(
                    previous_candle['high'], 
                    previous_candle['low'], 
                    previous_candle['close']
                )
        except Exception as e:
            logger.error(f"Pivot Fetch Error: {e}")
            pivots = {'pp': 0, 'r1': 0, 's1': 0, 'r2': 0, 's2': 0}

        
        
        # Calculate Trade Recommendation (What to buy?) - ALWAYS CALCULATE (WATCH MODE)
        recommendation = None
        try:
            # Determine SENTIMENT for Watchlist (If no signal, default based on Trend or just ATM Call)
            # Default to Call (CE) for Watchlist if neutral, or based on 15m trend
            watch_bias = 'CE'
            if reasons.get('trend_alignment', {}).get('15m') == 'BEAR':
                watch_bias = 'PE'
            
            # Use SIGNAL direction if available, else usage Watch Bias
            trade_direction = signal if signal else ('SELL' if watch_bias == 'PE' else 'BUY')
            
            # Select Strike (ATM)
            strike = self.strategy.get_atm_strike(current_futures_price, Config.INSTRUMENTS[symbol]['strike_step'])
            opt_type = 'CE' if trade_direction == 'BUY' else 'PE'
            expiry = self.ws_price_service.instrument_resolver.get_current_expiry(symbol)
            
            # Determine Guidance Message (Hinglish)
            guidance_msg = []
            
            # Trend Check
            trend_status = reasons.get('trend_alignment', {}).get('15m')
            if trend_status == 'BULL':
                guidance_msg.append("Trend Bullish hai.")
            elif trend_status == 'BEAR':
                guidance_msg.append("Trend Bearish hai.")
            else:
                guidance_msg.append("Trend Clear nahi hai.")

            # RSI Check
            rsi_data = reasons.get('rsi_filter', {}).get('rsi')
            rsi_val = float(rsi_data) if rsi_data is not None else 50.0
            
            if rsi_val > 60:
                guidance_msg.append(f"Momentum Strong hai ({rsi_val:.1f} > 60).")
            elif rsi_val < 40:
                guidance_msg.append(f"Momentum Weak hai ({rsi_val:.1f} < 40).")
            else:
                guidance_msg.append(f"Momentum Flat hai ({rsi_val:.1f}).")

            # Final Advice
            if signal:
                final_advice = "✅ Setup Clear hai. Trade le sakte ho!"
            elif trend_status == 'BULL' and rsi_val < 60:
                final_advice = "⏳ Trend Bullish hai par Momentum missing hai. Wait for RSI > 60."
            elif trend_status == 'BULL' and reasons.get('volume_expansion', {}).get('status') == 'FAIL':
                final_advice = "⚠️ Trend sahi hai par Volume kam hai. Trap ho sakta hai."
            elif trend_status == 'BEAR' and rsi_val > 40:
                final_advice = "⏳ Trend Bearish hai par Selling Momentum slow hai. Wait for RSI < 40."
            else:
                final_advice = "✋ Market confused hai. Abhi wait karna behtar hai."

            recommendation = {
                'instrument': f"{symbol} {expiry} {strike} {opt_type}",
                'strike': strike,
                'type': opt_type,
                'expiry': expiry,
                'action': 'BUY' if signal else 'WATCH', # New Field
                'entry_price': 'CMP', # Will be refined in frontend
                'signal_price': current_futures_price,
                'guidance': " ".join(guidance_msg) + " " + final_advice
            }
        except Exception as e:
            logger.error(f"Recommendation Error: {e}")

        self.signals[symbol] = {
            'direction': signal if signal else 'NONE',
            'source': 'Supertrend + RSI + Volume',
            'timestamp': now.strftime("%H:%M:%S"),
            'details': reasons,
            'recommendation': recommendation,
            'targets': {
                'current': current_futures_price,
                'pivot': pivots['pp'],
                'r1': pivots['r1'],
                's1': pivots['s1'],
                'r2': pivots['r2'],
                's2': pivots['s2']
            }
        }
        
        # Risk Check: Max Trades Per Day
        daily_trades = TradeInfo.query.filter(
            TradeInfo.date == now.date(),
            TradeInfo.symbol == symbol
        ).count()
        
        if not trading_allowed:
             return

        if daily_trades >= Config.MAX_TRADES_PER_DAY:
            logger.info(f"⛔ Max trades per day reached for {symbol}: {daily_trades}/{Config.MAX_TRADES_PER_DAY}")
            return
        
        # === RISK CHECK 2: MAX LOSS PER DAY (CRITICAL) ===
        today_closed_trades = TradeInfo.query.filter(
            TradeInfo.date == now.date(),
            TradeInfo.status == 'CLOSED'
        ).all()
        
        daily_pnl = sum([t.pnl or 0 for t in today_closed_trades])
        
        # CRITICAL: Stop trading if daily loss limit exceeded
        if daily_pnl <= -Config.MAX_LOSS_PER_DAY:
            logger.critical(f"🛑 MAX DAILY LOSS LIMIT HIT: ₹{daily_pnl:.2f} / -₹{Config.MAX_LOSS_PER_DAY}")
            
            # Send alert
            from notifications import send_telegram_message
            alert_msg = (f"⚠️ *TRADING HALTED*\n"
                        f"Daily Loss Limit Exceeded\n"
                        f"Loss: ₹{daily_pnl:.2f}\n"
                        f"Limit: -₹{Config.MAX_LOSS_PER_DAY}\n"
                        f"Time: {now.strftime('%H:%M:%S')}")
            send_telegram_message(alert_msg)
            return
        
        # Log remaining risk budget
        remaining_risk = Config.MAX_LOSS_PER_DAY + daily_pnl
        logger.info(f"💰 Daily P&L: ₹{daily_pnl:.2f} | Remaining Risk Budget: ₹{remaining_risk:.2f}")
        
        # === RISK CHECK 3: DRAWDOWN LIMITS (PERCENTAGE) ===
        # Using fixed starting balance for now (can be dynamic later)
        STARTING_BALANCE = 100000 
        can_trade_dd, dd_reason = self.risk_manager.check_drawdown_limits(0, STARTING_BALANCE)
        
        if not can_trade_dd:
            logger.critical(f"🛑 DRAWDOWN LIMIT HIT: {dd_reason}")
            return
        
        if signal:
            logger.info(f"✅ SIGNAL FOUND: {signal} for {symbol} at {current_futures_price}")
            
            # === CRITICAL: DOUBLE-CHECK NO OPEN TRADE EXISTS ===
            # This prevents race conditions where multiple orders could be placed
            existing_open_trade = TradeInfo.query.filter(
                TradeInfo.symbol == symbol,
                TradeInfo.date == now.date(),
                TradeInfo.status == 'OPEN'
            ).first()
            
            if existing_open_trade:
                logger.warning(f"⚠️ DUPLICATE ORDER PREVENTED: Open trade already exists for {symbol} (ID: {existing_open_trade.id})")
                return
            
            # Use pre-calculated values if available
            strike = recommendation['strike'] if recommendation else self.strategy.get_atm_strike(current_futures_price, Config.INSTRUMENTS[symbol]['strike_step'])
            opt_type = 'CE' if signal == 'BUY' else 'PE'
            expiry = recommendation['expiry'] if recommendation else self.ws_price_service.instrument_resolver.get_current_expiry(symbol)
            
            token = self.ws_price_service.instrument_resolver.get_option_token(symbol, expiry, strike, opt_type)
            trading_symbol = self.ws_price_service.instrument_resolver.get_trading_symbol_from_token(token) if token else None

            
            if token and trading_symbol:
                # --- ENTRY SCORE VALIDATION ---
                # 1. Get Delta (Real or Simulated)
                delta = 0.5 # Default for Paper/Fallback
                try:
                    # Always fetch delta if possible, even for Paper to simulate realistic scoring
                    d_val = self.get_option_delta(symbol, expiry, strike, opt_type)
                    if d_val is not None:
                        delta = d_val
                except Exception as e:
                     logger.warning(f"Delta fetch failed: {e}, using 0.5")
                
                # 2. Calculate Score
                delta_score = self.strategy.calculate_delta_score(delta)
                futures_score = reasons.get('futures_score', 0)
                total_score = futures_score + delta_score
                
                # 3. Log Breakdown
                if 'score_breakdown' not in reasons:
                    reasons['score_breakdown'] = {}
                reasons['score_breakdown']['delta'] = delta_score
                reasons['score_breakdown']['total'] = total_score
                
                logger.info(f"🏆 Entry Score: {total_score}/100 (Fut: {futures_score}, Delta: {delta_score})")
                
                # 4. Enforce Threshold
                if total_score < 70:
                    logger.info(f"⛔ Trade Rejected: Score {total_score} < 70")
                    # Update signal status to show rejection
                    self.signals[symbol]['details']['rejection'] = f"Score {total_score} < 70"
                    return

                # 5. EXECUTION
                # Get Price from WebSocket Service
                # Since we select ATM strike, it should already be subscribed by WS Service
                opt_ltp = self.ws_price_service.get_price(token)
                
                if opt_ltp is None or opt_ltp <= 0:
                    logger.warning(f"WebSocket Price not available for {trading_symbol}. Subscribing and skipping this cycle.")
                    self.ws_price_service.subscribe_active_trade(token, trading_symbol)
                    return
                    
                entry_price = opt_ltp
                
                # === DYNAMIC POSITION SIZING ===
                # Use margin from execution manager or fallback
                account_balance = getattr(self.execution, 'margin_available', 100000)
                lot_size = Config.INSTRUMENTS[symbol]['lot_size']
                
                # Estimate Hard SL (10% below entry) for risk calculation
                est_sl_price = entry_price * 0.90
                
                qty = self.risk_manager.calculate_position_size(
                    account_balance=account_balance,
                    entry_price=entry_price,
                    sl_price=est_sl_price,
                    lot_size=lot_size,
                    risk_pct=2.0  # 2% Risk per trade
                )
                
                logger.info(f"⚖️ Position Sizing: {qty} qty ({qty//lot_size} lots) at ₹{entry_price}")

                
                # === CRITICAL: ORDER SIDE MUST MATCH SIGNAL ===
                # BUY signal -> BUY CE option (bullish)
                # SELL signal -> BUY PE option (bearish, but we BUY the put)
                # In options trading, we always BUY the option (CE or PE)
                # The signal determines WHICH option to buy, not the order side
                order_side = 'BUY'  # Always BUY options (never SELL/write options)
                
                trade = self.execution.place_order(
                    symbol=trading_symbol, token=token, side=order_side, 
                    quantity=qty, price=entry_price 
                )
                
                if trade:
                    # === CRITICAL FIX: SEPARATE SIGNAL FROM ORDER SIDE ===
                    # trade.side = 'BUY' (already set by execution.place_order)
                    # This is the ACTUAL order action - we always BUY options
                    
                    # Store the STRATEGY signal separately for exit logic
                    trade.strategy_direction = signal  # 'BUY' (bullish/CE) or 'SELL' (bearish/PE)
                    
                    # For option buying, SL/Target are always based on premium movement
                    # BUY signal (CE): Premium increases = profit
                    # SELL signal (PE): Premium increases = profit
                    # Both use same SL/Target logic relative to entry premium
                    
                    trade.stop_loss = entry_price * 0.90  # 10% SL (premium drops 10%)
                    risk = entry_price - trade.stop_loss
                    trade.target = entry_price + (2 * risk)  # 2R Target (premium rises 20%)
                    trade.trailing_sl = trade.stop_loss  # Initialize TSL at SL
                    trade.entry_reason = f"FUT {current_futures_price} | Score:{total_score}"
                    db.session.commit()
                    
                    # === TELEGRAM NOTIFICATION (DIRECTION-AWARE) ===
                    signal_emoji = "🟢" if signal == 'BUY' else "🔴"
                    signal_label = "BULLISH (CE)" if signal == 'BUY' else "BEARISH (PE)"
                    
                    msg = (f"{signal_emoji} *{signal} TRADE PLACED* ({signal_label})\n"
                           f"Instrument: {symbol}\n"
                           f"Symbol: `{trading_symbol}`\n"
                           f"Entry: ₹{entry_price:.2f}\n"
                           f"Target: ₹{trade.target:.2f}\n"
                           f"Stop Loss: ₹{trade.stop_loss:.2f}\n"
                           f"Trailing SL: ₹{trade.trailing_sl:.2f}\n"
                           f"-----------------------\n"
                           f"Entry Score: {total_score}/100\n"
                           f"Futures Price: {current_futures_price}\n"
                           f"Time: {now.strftime('%H:%M:%S')}")
                    send_telegram_message(msg)
            else:
                logger.error("Token not found in InstrumentMaster")

    def get_option_delta(self, symbol, expiry_date, target_strike=None, option_type=None):
        """
        Calls Angel One Option Greek API via AngelAuth with intelligent caching.
        Filters for specific strike and option type if provided.
        
        Angel One Limits: 1 req/sec (STRICT)
        With 60s TTL: Max 2 instruments = 2 calls/min = negligible usage
        """
        try:
            now = datetime.now()
            expiry_str = expiry_date.strftime("%d%b%Y").upper()
            cache_key = f"{symbol}:{expiry_str}"
            
            # Check cache (60s TTL - Greeks change slowly)
            if cache_key in self.greeks_cache:
                cached = self.greeks_cache[cache_key]
                age = (now - cached['timestamp']).total_seconds()
                if age < self.greeks_cache_ttl:
                    logger.debug(f"Greeks Cache Hit: {cache_key} (age: {age:.1f}s)")
                    greeks_list = cached['data']
                    
                    # Process cached data
                    if target_strike and option_type:
                        for item in greeks_list:
                            item_strike = float(item.get('strikePrice', 0))
                            item_type = item.get('optionType', '')
                            
                            if abs(item_strike - target_strike) < 0.1 and item_type == option_type:
                                return float(item.get('delta', 0.5))
                        
                        logger.warning(f"Exact strike {target_strike} {option_type} not found in cached Greek Data")
                        return 0.5
                    
                    return 0.5
            
            # Cache miss - fetch from API
            logger.debug(f"Greeks API Call: {symbol} {expiry_str}")
            res_data = self.auth.get_option_greeks(symbol, expiry_str)
            
            if res_data.get('status') and res_data.get('data'):
                greeks_list = res_data['data']
                
                # Store in cache
                self.greeks_cache[cache_key] = {
                    'data': greeks_list,
                    'timestamp': now
                }
                
                # If target strike provided, find it
                if target_strike and option_type:
                    for item in greeks_list:
                        item_strike = float(item.get('strikePrice', 0))
                        item_type = item.get('optionType', '')
                        
                        if abs(item_strike - target_strike) < 0.1 and item_type == option_type:
                            return float(item.get('delta', 0.5))
                            
                    logger.warning(f"Exact strike {target_strike} {option_type} not found in Greek Data")
                    return 0.5
                
                return 0.5
                
        except Exception as e:
            logger.error(f"Error fetching option delta: {e}")
        return 0.5  # Default Pass



    # Removed get_current_expiry (Replaced by InstrumentMasterResolver)
