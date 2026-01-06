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
        self.ticker = None # WebSocket Ticker Instance
        self.last_signal_check = {} # { 'NIFTY': datetime }
        
    def set_ticker(self, ticker):
        self.ticker = ticker
        
        # Initialize default state for both instruments
        self.signals = {}
        # Initialize default state for snapshots (Signal Explanation)
        self.snapshot_history = {}
        self.latest_snapshot = {}
        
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
                    
                    if current_trade:
                        # Update Signal State to reflect Active Trade
                        self.signals[symbol]['direction'] = 'HOLD' # or signal if we knew it
                        self.signals[symbol]['recommendation'] = {
                             'action': 'HOLD', 
                             'instrument': current_trade.trading_symbol,
                             'entry_zone': 'ACTIVE',
                             'target': str(current_trade.target),
                             'stop_loss': str(current_trade.stop_loss),
                             'ltp': self.get_ltp(current_trade.instrument_token, current_trade.trading_symbol),
                             'token': current_trade.instrument_token, # Ensure LTP updates work
                             'guidance': f"🟢 Trade Active. Trailing SL: {current_trade.trailing_sl}"
                        }
                    else: 
                        # Only run full signal check logic if NO open trade
                        self.handle_signal_check(symbol, now)
                        
                    self.last_signal_check[symbol] = now
                    
        except Exception as e:
            logger.error(f"Process {symbol} Error: {e}", exc_info=True)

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

        # 2. Check Exit Condition
        should_exit, exit_price, reason = self.strategy.check_exit_condition(
            position, current_opt_price, now
        )
        
        if should_exit:
            logger.info(f"🚨 EXIT SIGNAL ({symbol}): {reason} at {current_opt_price}")
            if self.execution.close_position(trade.id, current_opt_price, reason):
                # Telegram Notification with Price
                msg = (f"🔴 *EXIT SIGNAL* ({symbol})\n"
                       f"Symbol: `{trade.trading_symbol}`\n"
                       f"Exit Price: ₹{current_opt_price}\n"
                       f"Reason: {reason}\n"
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
        
        inst = self.auth.get_instance()
        if not inst:
            logger.warning(f"Strategy Engine: Authentication Failed. Skipping {symbol}.")
            return

        val = inst.getCandleData({
            "exchange": fut_inst.exchange,
            "symboltoken": fut_token,
            "interval": "FIVE_MINUTE",
            "fromdate": from_date,
            "todate": to_date
        })
        
        if not val or not val.get('data'):
            logger.warning(f"No Live Data for {symbol} Futures")
            self.signals[symbol]['direction'] = 'NONE'
            self.signals[symbol]['recommendation'] = {
                 'action': 'WAIT', 
                 'instrument': symbol,
                 'guidance': '⚠️ Market Data Unavailable. Retrying...',
                 'entry_zone': 'WAIT',
                 'target': '--',
                 'stop_loss': '--'
            }
            return
            
        df_5m = pd.DataFrame(val['data'], columns=['date', 'open', 'high', 'low', 'close', 'volume'])
        df_5m['date'] = pd.to_datetime(df_5m['date'])
        df_5m.set_index('date', inplace=True)
        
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
            
            # --- STRICT RSI FILTER (User Request: RSI > 60 for Safe) ---
            if signal == 'BUY' and rsi_val < 60:
                signal = None # Downgrade to WAIT
                trade_direction = 'WATCH' # Shift to Watch mode
                why_downgrade = "RSI Safe Zone (< 60)"

            if rsi_val >= 60:
                guidance_msg.append(f"Momentum Strong hai ({rsi_val:.1f} > 60).")
            elif rsi_val <= 40:
                guidance_msg.append(f"Momentum Weak hai ({rsi_val:.1f} < 40).")
            else:
                guidance_msg.append(f"Momentum Flat hai ({rsi_val:.1f}).")

            # Final Advice
            if signal:
                final_advice = "✅ Setup Clear hai. Trade le sakte ho! (Safe Zone)"
            elif trend_status == 'BULL' and rsi_val < 60:
                final_advice = f"✋ RSI {rsi_val:.0f} hai (Not Safe). Buying ke liye RSI > 60 ka wait karein."
            elif trend_status == 'BULL' and reasons.get('volume_expansion', {}).get('status') == 'FAIL':
                final_advice = "⚠️ Trend sahi hai par Volume kam hai. Trap ho sakta hai."
            elif trend_status == 'BEAR' and rsi_val > 40:
                final_advice = "⏳ Trend Bearish hai par Selling Momentum slow hai. Wait for RSI < 40."
            else:
                final_advice = "✋ Market confused hai. Abhi wait karna behtar hai."

            # RECOMMENDATION LOGIC
            # 1. Fetch Option Token & LTP
            opt_token, opt_inst = get_option_token(symbol, expiry, strike, opt_type)
            opt_ltp = 0.0
            if opt_token:
                opt_ltp = self.get_ltp(opt_token, f"{symbol} {strike} {opt_type}")
                # Subscribe for real-time updates!
                if self.ticker:
                    self.ticker.subscribe_token(opt_token)
                
            # 2. Use Real-Time Futures Price if available for Targets
            # Try to get tick data if available for more "Live" feel
            rt_fut_price = current_futures_price
            if fut_token:
                 tick_price = self.get_ltp(fut_token, symbol)
                 if tick_price > 0:
                     rt_fut_price = tick_price

            # Calculate Entry Zone (CMP to CMP + Buffer)
            # For Options, buffer is usually small (e.g., 2-5 points)
            entry_buffer = 5.0 if symbol == 'BANKNIFTY' else 2.0
            entry_min = rt_fut_price 
            entry_max = rt_fut_price + entry_buffer
            
            # SL & Target Calculation (Risk:Reward 1:2)
            gw_sl_points = 50 if symbol == 'BANKNIFTY' else 20
            gw_target_points = gw_sl_points * 2
            
            est_sl = rt_fut_price - gw_sl_points if trade_direction == 'BUY' else rt_fut_price + gw_sl_points
            est_target = rt_fut_price + gw_target_points if trade_direction == 'BUY' else rt_fut_price - gw_target_points

            recommendation = {
                'instrument': f"{symbol} {expiry} {strike} {opt_type}",
                'strike': strike,
                'type': opt_type,
                'token': opt_token, # Send Token ID for Frontend Matching
                'expiry': expiry,
                'ltp': opt_ltp, # Real-Time Option Price
                'action': 'BUY' if signal else 'WATCH',
                'entry_zone': f"{entry_min:.0f} - {entry_max:.0f}",
                'target': f"{est_target:.0f}",
                'stop_loss': f"{est_sl:.0f}",
                'signal_price': rt_fut_price,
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
                    
                    # EVEN IF REJECTED, SUBSCRIBE TO TRACK PRICE IF INTERESTING
                    if token and self.ticker:
                         self.ticker.subscribe_token(token)
                         
                    return

                # 5. EXECUTION
                if self.ticker:
                     self.ticker.subscribe_token(token)
                     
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
                    # SL: 10%
                    trade.stop_loss = entry_price * 0.90
                    trade.entry_reason = f"FUT {current_futures_price} | {reasons}"
                    db.session.commit()
                    
                    # Detailed Telegram Notification
                    # Extract key params from reasons if available or just dump
                    
                    rsi_val = reasons.get('rsi_filter', {}).get('rsi', 'N/A')
                    trend_status = reasons.get('trend_alignment', {}).get('status', 'N/A')
                    vol_status = reasons.get('volume_expansion', {}).get('status', 'N/A')
                    
                    msg = (f"🟢 *ENTRY SIGNAL* ({symbol})\n"
                           f"Strategy: Supertrend + RSI + Volume\n"
                           f"Signal: *{signal}*\n"
                           f"Symbol: `{instrument.name}`\n"
                           f"Price: ₹{entry_price}\n"
                           f"SL: ₹{trade.stop_loss:.2f}\n"
                           f"-----------------------\n"
                           f"Futures Price: {current_futures_price}\n"
                           f"RSI: {rsi_val}\n"
                           f"Trend: {trend_status}\n"
                           f"Volume: {vol_status}\n"
                           f"Time: {now.strftime('%H:%M:%S')}")
                    send_telegram_message(msg)
            else:
                logger.error("Token not found in InstrumentMaster")

    def get_option_delta(self, symbol, expiry_date, target_strike=None, option_type=None):
        """
        Calls Angel One Option Greek API via AngelAuth.
        Filters for specific strike and option type if provided.
        """
        try:
            # Format: 26SEP2025
            expiry_str = expiry_date.strftime("%d%b%Y").upper()
            res_data = self.auth.get_option_greeks(symbol, expiry_str)
            
            if res_data.get('status') and res_data.get('data'):
                greeks_list = res_data['data']
                
                # If target strike provided, find it
                if target_strike and option_type:
                    for item in greeks_list:
                        # Angel strikePrice might be float or str.
                        item_strike = float(item.get('strikePrice', 0))
                        item_type = item.get('optionType', '')
                        
                        if abs(item_strike - target_strike) < 0.1 and item_type == option_type:
                            return float(item.get('delta', 0.5))
                            
                    # If exact not found, fallback to first or existing logic
                    logger.warning(f"Exact strike {target_strike} {option_type} not found in Greek Data")
                    return 0.5
                
                # Fallback: Return 0.5 if no target specified (Legacy support)
                return 0.5 
                
        except Exception as e:
            logger.error(f"Error fetching option delta: {e}")
        return 0.5 # Default Pass

    def get_ltp(self, token, symbol, exchange='NFO'):
        try:
            res = self.auth.get_instance().ltpData(exchange, symbol, token)
            if isinstance(res, dict) and 'data' in res:
                return res['data']['ltp']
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
