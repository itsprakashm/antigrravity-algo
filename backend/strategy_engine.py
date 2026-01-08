import pandas as pd
import numpy as np
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class StrategyEngine:
    def __init__(self):
        pass

    def calculate_atr(self, df, period=14):
        high = df['high']
        low = df['low']
        close = df['close']
        
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period).mean()
        return atr

    def calculate_rsi(self, series, period=14):
        delta = series.diff()
        gain = (delta.where(delta > 0, 0)).fillna(0)
        loss = (-delta.where(delta < 0, 0)).fillna(0)
        
        avg_gain = gain.rolling(window=period).mean()
        avg_loss = loss.rolling(window=period).mean()
        
        rs = avg_gain / avg_loss.replace(0, 1e-9)
        rsi = 100 - (100 / (1 + rs))
        return rsi

    def calculate_supertrend(self, df, period=10, multiplier=3):
        high = df['high']
        low = df['low']
        close = df['close']
        
        atr = self.calculate_atr(df, period)
        hl2 = (high + low) / 2
        upperband = hl2 + (multiplier * atr)
        lowerband = hl2 - (multiplier * atr)
        
        supertrend = pd.Series(index=df.index, dtype=float)
        direction = pd.Series(index=df.index, dtype=int) # 1 Bull, -1 Bear
        
        # Initialize
        direction.iloc[:period] = 1
        supertrend.iloc[:period] = lowerband.iloc[:period]

        for i in range(period, len(df)):
            if close.iloc[i] > supertrend.iloc[i-1]:
                supertrend.iloc[i] = lowerband.iloc[i]
                direction.iloc[i] = 1
            else:
                supertrend.iloc[i] = upperband.iloc[i]
                direction.iloc[i] = -1
                
            # Logic to keep bands flat if trend consistent
            if direction.iloc[i] == 1 and lowerband.iloc[i] < supertrend.iloc[i-1]:
                supertrend.iloc[i] = supertrend.iloc[i-1]
            if direction.iloc[i] == -1 and upperband.iloc[i] > supertrend.iloc[i-1]:
                supertrend.iloc[i] = supertrend.iloc[i-1]
                
            # Flip logic
            if direction.iloc[i] == 1 and close.iloc[i] < supertrend.iloc[i-1]:
                direction.iloc[i] = -1
                supertrend.iloc[i] = upperband.iloc[i]
            elif direction.iloc[i] == -1 and close.iloc[i] > supertrend.iloc[i-1]:
                direction.iloc[i] = 1
                supertrend.iloc[i] = lowerband.iloc[i]
                
        return supertrend, direction

    def calculate_volume_sma(self, df, period=20):
        return df['volume'].rolling(window=period).mean()

    def calculate_indicators(self, df):
        """
        add technical indicators to the dataframe manualy
        """
        try:
            df = df.copy()
            df['rsi'] = self.calculate_rsi(df['close'])
            df['atr'] = self.calculate_atr(df)
            df['vol_sma'] = self.calculate_volume_sma(df)
            
            st, st_dir = self.calculate_supertrend(df)
            df['supertrend_val'] = st
            df['supertrend_dir'] = st_dir
            
            return df
        except Exception as e:
            logger.error(f"Indicator Error: {e}")
            return df

    def classify_market_regime(self, df_15m):
        """
        Classifies market into: TRENDING, RANGE-BOUND, HIGH-VOLATILITY
        Based on 15m Charts provided.
        """
        try:
            # Need minimum data for 20MA
            if len(df_15m) < 25:
                return 'UNKNOWN', "Insufficient Data for Regime (Need 25+)"

            curr = df_15m.iloc[-1]
            
            # 1. HIGH VOLATILITY / NEWS CHECK
            # Rule: 15m candle body > 1.8 * Avg Body (20)
            # Ensure 'open' exists
            if 'open' not in df_15m.columns:
                 return 'UNKNOWN', "Open price missing"
                 
            body = abs(df_15m['close'] - df_15m['open'])
            avg_body = body.rolling(window=20).mean()
            
            # Safe extraction with None/NaN handling
            current_body = float(body.iloc[-1]) if pd.notna(body.iloc[-1]) else 0.0
            current_avg_body = float(avg_body.iloc[-1]) if pd.notna(avg_body.iloc[-1]) else 0.0
            
            # Avoid division by zero or extremely small bodies
            if current_avg_body > 0 and current_body > (1.8 * current_avg_body):
                return 'HIGH_VOLATILITY', f"Candle body {current_body:.2f} > 1.8x Avg {current_avg_body:.2f}"

            # 2. RANGE BOUND CHECK
            # Rule A: ATR(15m) < ATR_SMA(20)
            # Assumes 'atr' is already calculated in df_15m by calculate_indicators
            if 'atr' not in df_15m.columns:
                 # Fallback calculation if not present
                 atr_series = self.calculate_atr(df_15m)
                 atr_val = atr_series
            else:
                 atr_val = df_15m['atr']
                 
            atr_sma = atr_val.rolling(window=20).mean()
            
            # Safe extraction
            current_atr = float(atr_val.iloc[-1]) if pd.notna(atr_val.iloc[-1]) else 999.0
            current_atr_sma = float(atr_sma.iloc[-1]) if pd.notna(atr_sma.iloc[-1]) else 999.0
            
            if current_atr < current_atr_sma:
                return 'RANGE_BOUND', f"ATR {current_atr:.2f} < Avg {current_atr_sma:.2f}"
            
            # Rule B: Consecutive Supertrend Flips in last 5 candles
            if 'supertrend_dir' in df_15m.columns:
                recent_dirs = df_15m['supertrend_dir'].tail(5)
                # Count changes: non-zero diff
                flips = (recent_dirs.diff().abs() > 0).sum()
                if flips >= 2: # e.g. 1 -> -1 -> 1 is 2 flips
                     return 'RANGE_BOUND', f"Supertrend flips: {flips} in last 5 candles"
            
            # 3. TRENDING
            return 'TRENDING', "ATR healthy, no chop, no vol spike"
            
        except Exception as e:
            logger.error(f"Regime Check Error: {e}", exc_info=True)
            return 'ERROR', str(e)

    def check_entry_signal(self, df_5m, df_15m, symbol):
        """
        Signal Generation (FUTURES ONLY)
        Returns: (signal, reasons)
        - Market Regime Filter (NEW)
        - Trend (Supertrend)
        - Volume Expansion
        - RSI (Avoid Extremes)
        """
        reasons = {}
        try:
            # Increased data requirement for Regime Check (20 period MA)
            market_regime, regime_reason = self.classify_market_regime(df_15m)
            reasons['market_regime'] = {
                'status': market_regime,
                'reason': regime_reason
            }
            
            # STRICT REGIME FILTER
            if market_regime == 'HIGH_VOLATILITY':
                return None, reasons # STOP TRADING
            
            if market_regime == 'RANGE_BOUND':
                 return None, reasons # STOP TRADING (Strict)
            
            # Fallback if unknown (insufficient data), proceed with caution or block?
            # Strategy usually needs data. If unknown because of len < 25, 
            # but line below checks len < 30.
            
            if len(df_5m) < 30 or len(df_15m) < 25:
                reasons['data_length'] = f"Insufficient data: 5m={len(df_5m)}, 15m={len(df_15m)} (min 5m=30, 15m=25 required)"
                return None, reasons
                
            last_5m = df_5m.iloc[-1]
            last_15m = df_15m.iloc[-1]
            
            # 1. Trend Alignment
            trend_5m = last_5m['supertrend_dir']
            trend_15m = last_15m['supertrend_dir']
            
            reasons['trend_alignment'] = {
                '5m': 'BULL' if trend_5m == 1 else 'BEAR',
                '15m': 'BULL' if trend_15m == 1 else 'BEAR',
                'status': 'PASS' if trend_5m == trend_15m else 'FAIL'
            }
            
            if trend_5m != trend_15m:
                return None, reasons
                
            # 2. ENTRY SCORE CALCULATION (0-100)
            score = 0
            score_breakdown = {}
            
            # A. Supertrend Alignment (30 Points)
            # We already passed the hard check above, so we have alignment.
            score += 30
            score_breakdown['supertrend'] = 30
            
            # B. Volume vs SMA (Max 20 Points)
            vol = float(last_5m.get('volume', 0) or 0)
            vol_sma = float(last_5m.get('vol_sma', 0) or 0)
            vol_ratio = vol / vol_sma if vol_sma > 0 else 0
            
            reasons['volume_expansion'] = {
                'volume': vol,
                'vol_sma': vol_sma,
                'status': 'PASS' if vol > vol_sma else 'FAIL'
            }
            
            vol_pts = 0
            if vol_ratio >= 1.5:
                vol_pts = 20
            elif vol_ratio >= 1.2:
                vol_pts = 10
            
            score += vol_pts
            score_breakdown['volume'] = vol_pts
            score_breakdown['vol_ratio'] = round(vol_ratio, 2)
            
            # C. RSI Proximity to 50 (Max 20 Points)
            rsi = float(last_5m.get('rsi', 50) or 50) # Default to 50 if None
            if np.isnan(rsi): rsi = 50.0
            
            rsi_pts = 0
            
            status_rsi = 'Neutral'
            if rsi > 70: status_rsi = 'Overbought'
            elif rsi < 30: status_rsi = 'Oversold'
            elif rsi > 50: status_rsi = 'Bullish'
            elif rsi < 50: status_rsi = 'Bearish'

            reasons['rsi_filter'] = {
                'rsi': rsi,
                'status': 'PASS', # Legacy compatibility
                'rsistatus': status_rsi
            }
            
            if 45 <= rsi <= 55:
                rsi_pts = 20
            elif (40 <= rsi < 45) or (55 < rsi <= 60):
                rsi_pts = 10
                
            score += rsi_pts
            score_breakdown['rsi'] = rsi_pts
            score_breakdown['rsi_val'] = round(rsi, 2)
            
            # Store Partial Score for Live Engine (Delta added later)
            reasons['futures_score'] = score
            reasons['score_breakdown'] = score_breakdown
            
            # Determine Direction
            if trend_5m == 1:
                return 'BUY', reasons
            else:
                return 'SELL', reasons
        except Exception as e:
            logger.error(f"Signal Check Error: {e}")
            reasons['error'] = str(e)
            return None, reasons

    def calculate_delta_score(self, delta):
        """
        Delta closeness to 0.5:
        - 0.45 <= delta <= 0.55 -> 20 points
        - 0.40 <= delta < 0.45 or 0.55 < delta <= 0.60 -> 10 points
        """
        try:
            d = abs(delta)
            if 0.45 <= d <= 0.55:
                return 20
            elif (0.40 <= d < 0.45) or (0.55 < d <= 0.60):
                return 10
            return 0
        except:
            return 0

    def check_greeks(self, delta):
        # Legacy method kept for compatibility, but logic moved to score
        return True

    def check_exit_condition(self, position, current_price, current_time, time_exit_str="15:15"):
        """
        UNIFIED PREMIUM-BASED EXIT LOGIC FOR OPTIONS BUYING STRATEGY
        
        CRITICAL DESIGN PRINCIPLE:
        - We ALWAYS BUY options (never sell/write)
        - Both CE (Call) and PE (Put) are LONG PREMIUM positions
        - Exit logic is IDENTICAL for both: profit when premium rises, loss when premium falls
        
        STRICT PRIORITY ORDER (NON-NEGOTIABLE):
        1. Trailing Stop Loss (most restrictive)
        2. Hard Stop Loss
        3. Target
        4. Time-Based Exit (>= 15:15 IST)
        
        UNIFIED EXIT CONDITIONS (Same for CE and PE):
        - Exit if current_price <= Trailing SL (premium dropped, lock losses)
        - Exit if current_price <= Hard SL (premium dropped below threshold)
        - Exit if current_price >= Target (premium rose to profit target)
        - Exit if time >= 15:15 (force close at market)
        
        Args:
            position: dict with 'side', 'entry', 'sl', 'target', 'trailing_sl'
                     Note: 'side' is strategy direction (BUY/SELL) but exit logic is unified
            current_price: float, current option premium (LTP)
            current_time: datetime object
            time_exit_str: str, time-based exit threshold (HH:MM format)
            
        Returns:
            (should_exit: bool, exit_price: float, reason: str)
            exit_price is the ACTUAL fill price (current_price for market exits, defined level for SL/Target)
        """
        # === INSTRUMENT GUARD (MANDATORY) ===
        # This exit logic is ONLY valid for options buying
        # Futures require different logic (directional)
        instrument_type = position.get('instrument_type', 'OPTION')
        if instrument_type != 'OPTION':
            logger.error(f"CRITICAL: Exit logic called for non-option: {instrument_type}")
            raise ValueError(f"This exit engine is OPTIONS ONLY. Got: {instrument_type}")
        
        # === INPUT VALIDATION ===
        if current_price is None or current_price <= 0:
            logger.warning(f"Invalid current_price: {current_price}")
            return False, None, None, None
            
        # === EXTRACT EXIT LEVELS ===
        sl = float(position.get('sl', 0) or 0)
        target = float(position.get('target', 0) or 0) if position.get('target') else None
        trailing_sl = float(position.get('trailing_sl', 0) or 0) if position.get('trailing_sl') else None
        
        # === PRIORITY 1: TRAILING STOP LOSS ===
        # Premium fell to/below TSL → Exit
        # Applies identically to CE and PE (both long premium)
        if trailing_sl and trailing_sl > 0:
            if current_price <= trailing_sl:
                return True, trailing_sl, current_price, 'TRAILING_STOPLOSS'
        
        # === PRIORITY 2: HARD STOP LOSS ===
        # Premium fell to/below SL → Exit
        if sl and sl > 0:
            if current_price <= sl:
                return True, sl, current_price, 'STOPLOSS'
        
        # === PRIORITY 3: TARGET ===
        # Premium rose to/above target → Exit (profit)
        if target and target > 0:
            if current_price >= target:
                return True, target, current_price, 'TARGET'
        
        # === PRIORITY 4: TIME-BASED EXIT ===
        # Force close at market close
        # Returns None for exit_level (broker determines fill)
        try:
            exit_time = datetime.strptime(time_exit_str, "%H:%M").time()
            if current_time.time() >= exit_time:
                return True, None, current_price, 'TIME_EXIT'
        except Exception as e:
            logger.error(f"Time exit parsing error: {e}")
        
        # === NO EXIT CONDITION MET ===
        return False, None, None, None

    def check_reversal_exit(self, df_5m, df_15m, trade_side):
        """
        Checks if market reversed on BOTH 5m AND 15m timeframes.
        Returns True if reversal detected, False otherwise.
        
        LOGIC:
        - BUY trade: Exit if BOTH 5m AND 15m Supertrend turn BEARISH
        - SELL trade: Exit if BOTH 5m AND 15m Supertrend turn BULLISH
        """
        try:
            if len(df_5m) < 2 or len(df_15m) < 2:
                return False
            
            # Current Supertrend directions
            st_5m_dir = df_5m['supertrend_dir'].iloc[-1]
            st_15m_dir = df_15m['supertrend_dir'].iloc[-1]
            
            if trade_side == 'BUY':
                # Exit if BOTH turned bearish (-1)
                if st_5m_dir == -1 and st_15m_dir == -1:
                    logger.info("🔄 REVERSAL DETECTED: Both 5m & 15m turned BEARISH (was in BUY trade)")
                    return True
            
            elif trade_side == 'SELL':
                # Exit if BOTH turned bullish (1)
                if st_5m_dir == 1 and st_15m_dir == 1:
                    logger.info("🔄 REVERSAL DETECTED: Both 5m & 15m turned BULLISH (was in SELL trade)")
                    return True
            
            return False
            
        except Exception as e:
            logger.error(f"Reversal Check Error: {e}")
            return False
    
    def calculate_adx(self, df, period=14):
        """
        Computes ADX (Average Directional Index)
        """
        try:
            plus_dm = df['high'].diff()
            minus_dm = df['low'].diff()
            plus_dm[plus_dm < 0] = 0
            minus_dm[minus_dm > 0] = 0
            
            tr1 = df['high'] - df['low']
            tr2 = abs(df['high'] - df['close'].shift(1))
            tr3 = abs(df['low'] - df['close'].shift(1))
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            
            atr = tr.rolling(period).mean()
            
            plus_di = 100 * (plus_dm.ewm(alpha=1/period).mean() / atr)
            minus_di = 100 * (abs(minus_dm).ewm(alpha=1/period).mean() / atr)
            
            dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
            adx = dx.rolling(period).mean()
            return adx
        except Exception:
            return pd.Series(0, index=df.index)

    def update_trailing_sl(self, position, current_price, trend_strength='WEAK'):
        """
        UNIFIED PREMIUM-BASED TRAILING STOP LOSS FOR OPTIONS BUYING STRATEGY
        
        CRITICAL DESIGN PRINCIPLE:
        - We ALWAYS BUY options (never sell/write)
        - Both CE (Call) and PE (Put) are LONG PREMIUM positions
        - Trailing SL moves UP ONLY as premium increases (one-way movement)
        
        STRICT RULES:
        1. 1R Breakeven Rule: Once profit >= initial risk, SL moves to entry (risk-free)
        2. Trend-Adaptive Gaps:
           - STRONG trend: 1.5% gap (wider, let it breathe)
           - WEAK trend: 0.5% gap (tighter, lock profits)
        3. IMMUTABILITY: Trailing SL NEVER moves DOWN (backward movement forbidden)
        
        UNIFIED TRAILING LOGIC (Same for CE and PE):
        - As premium rises, SL trails below by gap_pct
        - SL can ONLY move UP (tightens)
        - SL NEVER moves DOWN (even if premium drops)
        
        Args:
            position: dict with 'side', 'entry', 'sl', 'trailing_sl'
                     Note: 'side' is strategy direction (BUY/SELL) but trailing logic is unified
            current_price: float, current option premium (LTP)
            trend_strength: str, 'STRONG' or 'WEAK'
            
        Returns:
            float: Updated trailing SL (or current SL if no update)
        """
        # === INSTRUMENT GUARD (MANDATORY) ===
        # This trailing logic is ONLY valid for options buying
        instrument_type = position.get('instrument_type', 'OPTION')
        if instrument_type != 'OPTION':
            logger.error(f"CRITICAL: Trailing SL called for non-option: {instrument_type}")
            raise ValueError(f"This trailing engine is OPTIONS ONLY. Got: {instrument_type}")
        
        # === INPUT VALIDATION ===
            
        entry = float(position.get('entry', 0))
        sl = float(position.get('sl', 0))
        current_sl = position.get('trailing_sl')
        
        # Initialize trailing SL to hard SL if not set
        if current_sl is None or current_sl == 0:
            current_sl = sl
        else:
            current_sl = float(current_sl)
        
        # Validate inputs
        if entry <= 0 or sl <= 0 or current_price <= 0:
            logger.warning(f"Invalid price data: entry={entry}, sl={sl}, current={current_price}")
            return current_sl
        
        # === 1. CALCULATE RISK (1R) ===
        risk = abs(entry - sl)
        if risk == 0:
            risk = entry * 0.05  # Fallback: 5% of entry
        
        # === 2. CALCULATE UNREALIZED PROFIT ===
        # UNIFIED LOGIC: For all option buyers, profit = premium increase
        profit = current_price - entry
        
        # === 3. ENFORCE 1R BREAKEVEN RULE ===
        # Once profit >= 1R, move SL to entry (risk-free trade)
        # This triggers ONCE per trade and is logged
        breakeven_triggered = position.get('breakeven_triggered', False)
        
        if profit >= risk and not breakeven_triggered:
            # UNIFIED: SL cannot be below entry for any option buyer
            if current_sl < entry:
                logger.info(f"🎯 BREAKEVEN TRIGGERED: SL moved to entry ₹{entry:.2f} (profit={profit:.2f}, risk={risk:.2f})")
                current_sl = entry
                # Mark breakeven as triggered (caller should persist this)
                position['breakeven_triggered'] = True
            else:
                current_sl = max(current_sl, entry)
        
        # === 4. CALCULATE DYNAMIC TRAILING GAP ===
        # Trend-adaptive: Strong trend = wider gap, Weak trend = tighter gap
        if trend_strength == 'STRONG':
            gap_pct = 0.015  # 1.5% gap (let winners run)
        else:
            gap_pct = 0.005  # 0.5% gap (lock profits quickly)
        
        trail_gap = current_price * gap_pct  # Gap based on current premium
        
        # === 5. UPDATE TRAILING SL (UNIFIED ONE-WAY MOVEMENT) ===
        # CRITICAL: For ALL options (CE and PE), SL trails BELOW premium
        # As premium rises, SL moves UP (tightens)
        # SL NEVER moves DOWN (backward movement forbidden)
        
        potential_new_sl = current_price - trail_gap
        
        # === ENFORCE INVARIANTS (MANDATORY) ===
        # 1. new_trailing_sl >= old_trailing_sl (upward only)
        # 2. new_trailing_sl >= stop_loss (never below hard SL)
        
        if potential_new_sl > current_sl:
            # Invariant check: Ensure new SL >= hard SL
            if potential_new_sl < sl:
                logger.warning(f"Invariant violation: potential_sl={potential_new_sl:.2f} < hard_sl={sl:.2f}. Clamping.")
                potential_new_sl = sl
            
            return potential_new_sl
        
        # === NO UPDATE: RETURN CURRENT SL ===
        # SL remains unchanged if:
        # - Premium hasn't risen enough
        # - New SL would move backward (forbidden)
        # - Invariants would be violated
        return current_sl

    def get_atm_strike(self, spot_price, step=50):
        return round(spot_price / step) * step

    def calculate_pivot_points(self, high, low, close):
        """
        Calculate Standard Pivot Points (P, R1, S1, R2, S2).
        Returns: dict with keys 'pp', 'r1', 's1', 'r2', 's2'
        """
        try:
            pp = (high + low + close) / 3
            r1 = (2 * pp) - low
            s1 = (2 * pp) - high
            r2 = pp + (high - low)
            s2 = pp - (high - low)
            
            return {
                'pp': pp,
                'r1': r1,
                's1': s1,
                'r2': r2,
                's2': s2
            }
        except Exception as e:
            logger.error(f"Pivot Calc Error: {e}")
            return {'pp': 0, 'r1': 0, 's1': 0, 'r2': 0, 's2': 0}
