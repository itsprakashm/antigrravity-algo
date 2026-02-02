import pandas as pd
import numpy as np
import logging
from datetime import datetime
from ignition_engine import IgnitionEngine

logger = logging.getLogger(__name__)

class StrategyEngine:
    """
    Core trading logic engine.
    - Probabilistic Signal Generation (NO HARD BLOCKS)
    - Numeric confidence (0-100)
    - Direction-aware exit logic
    - Score clamping to 0-100
    """
    
    def __init__(self):
        # Initialize Ignition Engine for volatility blast detection
        self.ignition = IgnitionEngine()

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
        Classifies market context.
        Returns: (Regime, ScorePenalty, Reason)
        """
        try:
            if len(df_15m) < 25:
                return 'UNKNOWN', -10, "Insufficient Data"

            # Ensure indicators exist
            if 'supertrend_dir' not in df_15m.columns:
                df_15m = self.calculate_indicators(df_15m)

            # 1. Volatility Check
            body = abs(df_15m['close'] - df_15m['open'])
            avg_body = body.rolling(window=20).mean()
            
            current_body = float(body.iloc[-1]) if pd.notna(body.iloc[-1]) else 0.0
            current_avg_body = float(avg_body.iloc[-1]) if pd.notna(avg_body.iloc[-1]) else 0.0
            
            if current_avg_body > 0 and current_body > (2.5 * current_avg_body):
                return 'HIGH_VOLATILITY', -30, "Extreme Volatility Spike"

            # 2. Chop/Range Check (ATR vs SMA)
            atr_val = df_15m.get('atr', self.calculate_atr(df_15m))
            atr_sma = atr_val.rolling(window=20).mean()
            
            current_atr = float(atr_val.iloc[-1]) if pd.notna(atr_val.iloc[-1]) else 999.0
            current_atr_sma = float(atr_sma.iloc[-1]) if pd.notna(atr_sma.iloc[-1]) else 999.0
            
            if current_atr < (current_atr_sma * 0.8):
                return 'RANGE_BOUND', -20, "Low Volatility/Chop"
            
            # 3. Supertrend Flip Frequency (Choppiness)
            recent_dirs = df_15m['supertrend_dir'].tail(10)
            flips = (recent_dirs.diff().abs() > 0).sum()
            if flips >= 3:
                return 'CHOPPY', -25, "Frequent Trend Flips"
            
            return 'TRENDING', 0, "Stable Trend"
            
        except Exception as e:
            logger.error(f"Regime Check Error: {e}")
            return 'ERROR', 0, str(e)

    def check_entry_signal(self, df_5m, df_15m):
        """
        Generates Probabilistic Signal with STRICT guarantees:
        
        Returns: (Action, Confidence, Score, Reasons)
        - Action: BUY, SELL, HOLD
        - Confidence: 0-100 (NUMERIC ONLY)
        - Score: 0-100 (STRICTLY CLAMPED)
        - Reasons: dict with full transparency
        
        NO HARD BLOCKS - only penalties affect score
        """
        reasons = {}
        score = 0
        
        try:
            # 1. Data Validation
            if df_5m is None or df_15m is None or len(df_5m) < 20:
                return 'HOLD', 0, 0, {'error': 'Insufficient Data'}

            last_5m = df_5m.iloc[-1]
            last_15m = df_15m.iloc[-1]

            # 1.5 Ensure Indicators exist
            if 'supertrend_dir' not in df_5m.columns:
                df_5m = self.calculate_indicators(df_5m)
                last_5m = df_5m.iloc[-1]
            
            if 'supertrend_dir' not in df_15m.columns:
                df_15m = self.calculate_indicators(df_15m)
                last_15m = df_15m.iloc[-1]
            
            # 2. Regime Filter (Influence via penalty, NOT block)
            regime, penalty, regime_reason = self.classify_market_regime(df_15m)
            # Apply penalty with floor to prevent negative base score
            score = max(5, 20 + penalty)  # Ensure base score stays positive
            reasons['regime'] = f"{regime} ({penalty:+d} pts)"
            
            # 3. Trend Alignment (Primary Driver)
            trend_5m = last_5m['supertrend_dir']
            trend_15m = last_15m['supertrend_dir']
            
            # Default direction based on 5m for evaluation
            direction = 'BUY' if trend_5m == 1 else 'SELL'
            
            if trend_5m == trend_15m:
                score += 40
                reasons['trend'] = f"Aligned {int(trend_5m)} (+40 pts)"
                aligned = True
            else:
                # PENALTY instead of block - use max to prevent going below 0
                score = max(0, score - 30)  # Heavy penalty but keep non-negative
                aligned = False
                reasons['trend'] = f"Misaligned (-30 pts)"

            # 4. Momentum (RSI)
            rsi = last_5m.get('rsi', 50)
            if direction == 'BUY':
                if 50 <= rsi <= 70:
                    score += 20
                    reasons['rsi'] = f"BullishZone {rsi:.1f} (+20)"
                elif rsi > 70:
                    score -= 10
                    reasons['rsi'] = f"Overbought {rsi:.1f} (-10)"
                elif 40 < rsi < 50:
                    score += 5
                    reasons['rsi'] = f"Recovering {rsi:.1f} (+5)"
                else: 
                    score -= 20
                    reasons['rsi'] = f"Divergence {rsi:.1f} (-20)"
            else: # SELL
                if 30 <= rsi <= 50:
                    score += 20
                    reasons['rsi'] = f"BearishZone {rsi:.1f} (+20)"
                elif rsi < 30:
                    score -= 10
                    reasons['rsi'] = f"Oversold {rsi:.1f} (-10)"
                elif 50 < rsi < 60:
                    score += 5
                    reasons['rsi'] = f"Weakening {rsi:.1f} (+5)"
                else:
                    score -= 20
                    reasons['rsi'] = f"Divergence {rsi:.1f} (-20)"

            # 5. Volume Confirmation
            vol = last_5m.get('volume', 0)
            vol_sma = last_5m.get('vol_sma', 0)
            if vol > vol_sma:
                score += 20
                reasons['volume'] = "High (+20)"
            else:
                score += 5 
                reasons['volume'] = "Normal (+5)"

            # 6. CLAMP SCORE to 0-100 range (CRITICAL)
            # Safety check: score should already be non-negative from logic above
            if score < 0:
                logger.warning(f"⚠️ Score went negative ({score}) before clamp - logic bug!")
            score = max(0, min(100, score))
            reasons['total_score'] = score
            
            # 7. Derive Confidence from Score (NUMERIC 0-100)
            confidence = score  # Direct mapping
            
            # 8. IGNITION ENGINE - Volatility Blast Detection
            # Compute ignition score before final decision
            ignition_result = self.ignition.compute_ignition_score(df_5m)
            reasons['ignition'] = ignition_result  # Add to reasons for debugging
            
            # 9. Final Action Decision with IGNITION GATE + DIRECTION ALIGNMENT
            # Entry requires ALL THREE:
            # - MQS Score >= 55 (strategy confidence)
            # - Ignition Score >= 60 (volatility blast detected)
            # - Direction Alignment (MQS and Ignition agree)
            
            # Keep MQS direction from trend analysis
            mqs_direction = direction  # BUY or SELL from trend
            
            # Get ignition direction and map to BUY/SELL
            ignition_dir = ignition_result['direction']  # CALL or PUT
            
            # Map ignition direction: CALL -> BUY, PUT -> SELL
            mapped_ignition_dir = 'BUY' if ignition_dir == 'CALL' else 'SELL'
            
            # Check direction alignment
            direction_aligned = (mqs_direction == mapped_ignition_dir)
            reasons['direction_alignment'] = direction_aligned
            reasons['mqs_direction'] = mqs_direction
            reasons['ignition_direction'] = ignition_dir
            reasons['mapped_ignition_direction'] = mapped_ignition_dir
            
            if score < 55:
                # MQS too low
                action = 'HOLD'
                reasons['block_reason'] = f'MQS score too low: {score}/100 (need 55+)'
            elif ignition_result['ignition_score'] < 60:
                # No volatility ignition detected
                action = 'HOLD'
                reasons['block_reason'] = f"Ignition too low: {ignition_result['ignition_score']}/100 (need 60+)"
            elif not direction_aligned:
                # Directions don't match - conflicting signals
                action = 'HOLD'
                reasons['block_reason'] = f'Direction mismatch: MQS={mqs_direction}, Ignition={ignition_dir}'
            else:
                # ALL conditions met - execute with ignition direction
                action = ignition_dir  # Use CALL or PUT from ignition
                reasons['direction_source'] = f'Ignition ({ignition_dir}) aligned with MQS ({mqs_direction})'
                
                # Store ignition candle high/low for structural stop loss
                reasons['ignition_candle_high'] = float(df_5m.iloc[-1]['high'])
                reasons['ignition_candle_low'] = float(df_5m.iloc[-1]['low'])
            
            return action, confidence, score, reasons

        except Exception as e:
            logger.error(f"Signal Logic Error: {e}", exc_info=True)
            return 'HOLD', 0, 0, {'error': str(e)}

    def calculate_delta_score(self, delta):
        d = abs(delta)
        if 0.45 <= d <= 0.60:
            return 10
        elif 0.30 <= d < 0.45:
            return 5
        return 0

    def get_atm_strike(self, spot_price, step=50):
        return round(spot_price / step) * step
    
    def check_exit_condition(self, position, current_price, current_time, time_exit_str="15:15", underlying_price=None):
        """
        DIRECTION-AWARE Exit Logic for LONG OPTIONS
        
        Exit Priority:
        1. Time Exit (15:15)
        2. Structural SL (underlying breaks ignition candle high/low)
        3. Trailing Stop Loss (premium-based)
        4. Hard Stop Loss (premium-based)
        5. Target (premium-based)
        
        For CE (Call): Entry is BUY, profit when price goes UP
        For PE (Put): Entry is BUY, profit when price goes UP (premium increases when underlying falls)
        
        Both are LONG positions, so exit logic is consistent:
        - TSL/SL below current price (price falling triggers exit)
        - Target above current price (price rising hits target)
        
        Args:
            position: dict with 'sl', 'target', 'trailing_sl', 'structure_sl', 'option_type'
            current_price: Current option premium price
            current_time: Current datetime
            time_exit_str: Time exit string (default "15:15")
            underlying_price: Current underlying futures/spot price (for structural SL)
        
        Returns: (should_exit, exit_price, reason)
        """
        # Validate inputs
        if not current_price or current_price <= 0:
            return False, 0, None
            
        sl = float(position.get('sl', 0))
        target = float(position.get('target', 0))
        tsl = float(position.get('trailing_sl', 0))
        structure_sl = float(position.get('structure_sl', 0))
        option_type = position.get('option_type', '').upper()  # CALL or PUT
        
        # 1. Time Exit
        try:
            exit_time = datetime.strptime(time_exit_str, "%H:%M").time()
            if current_time.time() >= exit_time:
                return True, current_price, "TIME_EXIT"
        except:
            pass

        # 2. STRUCTURAL STOP LOSS (Highest Priority after time)
        # Based on underlying price breaking ignition candle structure
        if structure_sl > 0 and underlying_price and underlying_price > 0:
            if option_type == 'CALL':
                # For CALL: Exit if underlying breaks below ignition candle low
                if underlying_price <= structure_sl:
                    logger.info(f"🔻 STRUCTURAL SL HIT (CALL): Underlying {underlying_price} <= {structure_sl}")
                    return True, current_price, "STRUCTURAL_SL_CALL"
            elif option_type == 'PUT':
                # For PUT: Exit if underlying breaks above ignition candle high
                if underlying_price >= structure_sl:
                    logger.info(f"🔺 STRUCTURAL SL HIT (PUT): Underlying {underlying_price} >= {structure_sl}")
                    return True, current_price, "STRUCTURAL_SL_PUT"

        # 3. Trailing Stop (Premium-based)
        # For LONG: Exit if price falls to or below TSL
        if tsl > 0 and current_price <= tsl:
            return True, tsl, "TRAILING_SL"

        # 4. Hard Stop Loss (Premium-based)
        # For LONG: Exit if price falls to or below SL
        if sl > 0 and current_price <= sl:
            return True, sl, "HARD_SL"

        # 5. Target (Premium-based)
        # For LONG: Exit if price rises to or above Target
        if target > 0 and current_price >= target:
            return True, target, "TARGET"

        return False, 0, None

    def update_trailing_sl(self, position, current_price):
        """
        Updates TSL for LONG positions.
        TSL only moves UP (protecting profit as price rises).
        Priority: 20% Trail → Breakeven → Standard Trail → Hold
        """
        entry = float(position.get('entry', 0))
        current_tsl = float(position.get('trailing_sl', 0) or position.get('sl', 0))
        
        if current_price <= entry:
            return current_tsl
            
        # Profit Protection Logic - Clear Priority Order
        profit_pct = (current_price - entry) / entry
        
        # Determine new TSL based on profit level (single decision path)
        if profit_pct >= 0.20:
            # High profit: Aggressive trail at 90% of current price
            new_tsl = current_price * 0.90
        elif profit_pct >= 0.10:
            # Medium profit: Move to breakeven
            new_tsl = entry
        else:
            # Low profit: Standard trail at 85% of current price
            new_tsl = current_price * 0.85
        
        # TSL only moves UP, never down
        return max(new_tsl, current_tsl)
