import time
import logging
import requests
from datetime import datetime, timedelta
import pandas as pd
from models import db, InstrumentMaster, TradeInfo
from config import Config
from notifications import send_telegram_message
from websocket_ticker import TICKER_STATUS
from token_manager import get_current_futures_token, get_option_token

logger = logging.getLogger(__name__)

class LiveTradingEngine:
    def __init__(self, app, angel_auth, strategy_engine, execution_manager, data_loader):
        self.app = app
        self.auth = angel_auth
        self.strategy = strategy_engine
        self.execution = execution_manager
        self.loader = data_loader
        self.running = False
        self.last_signal_check = {} # { 'NIFTY': datetime }
        
        # Initialize default state for both instruments
        self.signals = {}
        # Initialize default state for snapshots (Signal Explanation)
        self.snapshot_history = {}
        self.latest_snapshot = {}
        
        # LTP Cache to prevent rate limit violations
        # Angel One limit: 10 req/sec, 500 req/min, 5000 req/hour
        self.ltp_cache = {}  # {token: {'price': float, 'timestamp': datetime}}
        self.ltp_cache_ttl = 2  # seconds (allows max 0.5 req/sec per token)
        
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
            fut_token, fut_inst = get_current_futures_token(symbol, now.date())
            if not fut_token: return

            from_date = (now - timedelta(days=5)).strftime('%Y-%m-%d %H:%M')
            to_date = now.strftime('%Y-%m-%d %H:%M')
            
            # Fetch 15m
            params = {
                "exchange": fut_inst.exchange,
                "symboltoken": fut_token,
                "interval": "FIFTEEN_MINUTE",
                "fromdate": from_date,
                "todate": to_date
            }
            val = self.auth.get_instance().getCandleData(params)
            
            if val and val.get('data'):
                df_15m = pd.DataFrame(val['data'], columns=['date', 'open', 'high', 'low', 'close', 'volume'])
                df_15m['date'] = pd.to_datetime(df_15m['date'])
                df_15m.set_index('date', inplace=True)
                
                # Sanitize Data
                numeric_cols = ['open', 'high', 'low', 'close', 'volume']
                for col in numeric_cols:
                    if col in df_15m.columns:
                        df_15m[col] = pd.to_numeric(df_15m[col], errors='coerce').fillna(0)
                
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
            logger.error(f"Process {symbol} Error: {e}")

    def handle_open_trade(self, trade, symbol, now):
        """
        High frequency exit monitoring
        """
        # Get Current LTP from WebSocket or API
        opt_token = trade.instrument_token
        current_opt_price = self.get_ltp(opt_token, trade.trading_symbol)
        
        if current_opt_price <= 0:
            return

        # 1. Update Trailing SL
        position = {
            'side': trade.side,
            'entry': trade.entry_price,
            'sl': trade.stop_loss if trade.stop_loss else 0,
            'target': trade.target if trade.target else 0,
            'trailing_sl': trade.trailing_sl
        }
        
        # Dynamic Trailing based on Market Trend
        trend_strength = self.market_state.get(symbol, {}).get('trend_strength', 'WEAK')
        
        new_sl = self.strategy.update_trailing_sl(position, current_opt_price, trend_strength)
        if new_sl and new_sl != trade.trailing_sl:
            trade.trailing_sl = new_sl
            db.session.commit()
            position['trailing_sl'] = new_sl 

        # 2. Check Standard Exit Conditions (TSL, SL, Target, Time)
        should_exit, exit_price, reason = self.strategy.check_exit_condition(
            position, current_opt_price, now
        )
        
        # 3. Check Reversal Exit (if standard exits not triggered)
        if not should_exit:
            try:
                # Fetch live data for reversal check
                fut_token, fut_inst = get_current_futures_token(symbol, now.date())
                if fut_token:
                    from_date = (now - timedelta(days=3)).strftime('%Y-%m-%d %H:%M')
                    to_date = now.strftime('%Y-%m-%d %H:%M')
                    
                    # 5m data
                    val_5m = self.auth.get_instance().getCandleData({
                        "exchange": fut_inst.exchange,
                        "symboltoken": fut_token,
                        "interval": "FIVE_MINUTE",
                        "fromdate": from_date,
                        "todate": to_date
                    })
                    
                    if val_5m and val_5m.get('data'):
                        df_5m = pd.DataFrame(val_5m['data'], columns=['date', 'open', 'high', 'low', 'close', 'volume'])
                        df_5m['date'] = pd.to_datetime(df_5m['date'])
                        df_5m.set_index('date', inplace=True)
                        
                        # Sanitize
                        for col in ['open', 'high', 'low', 'close', 'volume']:
                            if col in df_5m.columns:
                                df_5m[col] = pd.to_numeric(df_5m[col], errors='coerce').fillna(0)
                        
                        # Resample to 15m
                        df_15m = df_5m.resample('15min').agg({
                            'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
                        }).dropna()
                        
                        # Calculate indicators
                        df_5m = self.strategy.calculate_indicators(df_5m)
                        df_15m = self.strategy.calculate_indicators(df_15m)
                        
                        # Check reversal
                        if self.strategy.check_reversal_exit(df_5m, df_15m, trade.side):
                            should_exit = True
                            exit_price = current_opt_price
                            reason = 'REVERSAL_EXIT'
                            logger.info(f"🔄 REVERSAL EXIT triggered for {symbol}")
                            
            except Exception as e:
                logger.error(f"Reversal check failed in handle_open_trade: {e}")
        
        # 4. Execute Exit if Triggered
        if should_exit:
            logger.info(f"🚨 EXIT SIGNAL ({symbol}): {reason} at {exit_price}")
            if self.execution.close_position(trade.id, exit_price, reason):
                # Fetch updated trade to get P&L (calculated by execution manager)
                closed_trade = TradeInfo.query.get(trade.id)
                pnl = closed_trade.pnl if closed_trade and closed_trade.pnl else 0
                
                # Enhanced Telegram Exit Notification (with P&L)
                msg = (f"🔴 *TRADE EXITED*\n"
                       f"Instrument: {symbol}\n"
                       f"Symbol: `{trade.trading_symbol}`\n"
                       f"Exit Price: ₹{exit_price:.2f}\n"
                       f"Exit Reason: {reason}\n"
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
        fut_token, fut_inst = get_current_futures_token(symbol, now.date())
        if not fut_token:
            logger.warning(f"No Futures Token found for {symbol}")
            return

        from_date = (now - timedelta(days=5)).strftime('%Y-%m-%d %H:%M')
        to_date = now.strftime('%Y-%m-%d %H:%M')
        
        val = self.auth.get_instance().getCandleData({
            "exchange": fut_inst.exchange,
            "symboltoken": fut_token,
            "interval": "FIVE_MINUTE",
            "fromdate": from_date,
            "todate": to_date
        })
        
        if not val or not val.get('data'):
            logger.warning(f"No Live Data for {symbol} Futures")
            return
            
        df_5m = pd.DataFrame(val['data'], columns=['date', 'open', 'high', 'low', 'close', 'volume'])
        df_5m['date'] = pd.to_datetime(df_5m['date'])
        df_5m.set_index('date', inplace=True)
        
        # Sanitize Data: Ensure numeric types and handle None/NaN
        numeric_cols = ['open', 'high', 'low', 'close', 'volume']
        for col in numeric_cols:
            if col in df_5m.columns:
                df_5m[col] = pd.to_numeric(df_5m[col], errors='coerce').fillna(0)
        
        df_15m = df_5m.resample('15min').agg({
            'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
        }).dropna()
        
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
                    expiry = self.get_current_expiry(symbol, now.date())
                    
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
            daily_val = self.auth.get_instance().getCandleData({
                "exchange": fut_inst.exchange,
                "symboltoken": fut_token,
                "interval": "ONE_DAY",
                "fromdate": (now - timedelta(days=5)).strftime('%Y-%m-%d %H:%M'),
                "todate": now.strftime('%Y-%m-%d %H:%M')
            })
            
            pivots = {'pp': 0, 'r1': 0, 's1': 0, 'r2': 0, 's2': 0}
            if daily_val and daily_val.get('data'):
                # Get previous day candle (last completed candle)
                df_daily = pd.DataFrame(daily_val['data'], columns=['date', 'open', 'high', 'low', 'close', 'volume'])
                # Last candle in valid data is likely "today" if market is open, so we take -2 or check dates
                # But typically D-1 is the second to last if today's candle exists
                previous_candle = df_daily.iloc[-2] if len(df_daily) > 1 else df_daily.iloc[-1]
                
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
            expiry = self.get_current_expiry(symbol, now.date())
            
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
            return
        
        if signal:
            logger.info(f"✅ SIGNAL FOUND: {signal} for {symbol} at {current_futures_price}")
            
            # Use pre-calculated values if available
            strike = recommendation['strike'] if recommendation else self.strategy.get_atm_strike(current_futures_price, Config.INSTRUMENTS[symbol]['strike_step'])
            opt_type = 'CE' if signal == 'BUY' else 'PE'
            expiry = recommendation['expiry'] if recommendation else self.get_current_expiry(symbol, now.date())
            
            token, instrument = get_option_token(symbol, expiry, strike, opt_type)
            
            if token and instrument:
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
                opt_ltp = self.get_ltp(token, instrument.name)
                if opt_ltp <= 0:
                    logger.warning("Could not fetch Option LTP. Skipping.")
                    return
                    
                entry_price = opt_ltp
                qty = instrument.lot_size
                
                trade = self.execution.place_order(
                    symbol=instrument.name, token=token, side='BUY', 
                    quantity=qty, price=entry_price 
                )
                
                if trade:
                    # Calculate SL, Target, and Trailing SL
                    trade.stop_loss = entry_price * 0.90  # 10% SL
                    risk = entry_price - trade.stop_loss
                    trade.target = entry_price + (2 * risk)  # 2R Target
                    trade.trailing_sl = trade.stop_loss  # Initialize TSL at SL
                    trade.entry_reason = f"FUT {current_futures_price} | Score:{total_score}"
                    db.session.commit()
                    
                    # Enhanced Telegram Entry Notification (with Target & SL)
                    msg = (f"🟢 *BUY TRADE PLACED*\n"
                           f"Instrument: {symbol}\n"
                           f"Symbol: `{instrument.name}`\n"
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

    def get_ltp(self, token, symbol, exchange='NFO'):
        """
        Get LTP with intelligent caching to prevent rate limit violations.
        
        Angel One Limits:
        - 10 req/sec
        - 500 req/min  
        - 5000 req/hour
        
        With 2s TTL cache:
        - Max 0.5 req/sec per token
        - 30 req/min per token
        - 1800 req/hour per token
        
        For 2 open positions: 3600 calls/hour = 72% of limit (SAFE)
        """
        try:
            now = datetime.now()
            cache_key = f"{exchange}:{token}"
            
            # Check cache
            if cache_key in self.ltp_cache:
                cached = self.ltp_cache[cache_key]
                age = (now - cached['timestamp']).total_seconds()
                if age < self.ltp_cache_ttl:
                    logger.debug(f"LTP Cache Hit: {symbol} = {cached['price']} (age: {age:.1f}s)")
                    return cached['price']
            
            # Cache miss or expired - fetch from API
            logger.debug(f"LTP API Call: {symbol} ({token})")
            res = self.auth.get_instance().ltpData(exchange, symbol, token)
            if res and 'data' in res:
                price = res['data']['ltp']
                self.ltp_cache[cache_key] = {
                    'price': price,
                    'timestamp': now
                }
                return price
        except Exception as e:
            logger.error(f"Error fetching LTP for {symbol} ({token}): {e}")
        return 0.0

    def get_current_expiry(self, symbol, current_date):
        with self.app.app_context():
            exp = db.session.query(InstrumentMaster.expiry).filter(
                InstrumentMaster.symbol == symbol,
                InstrumentMaster.expiry >= current_date
            ).order_by(InstrumentMaster.expiry).distinct().first()
            return exp[0] if exp else current_date
