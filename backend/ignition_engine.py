"""
Volatility Ignition Engine

Detects explosive volatility conditions for options buying opportunities.
Analyzes range expansion, volume surges, and candle strength.
"""

import pandas as pd
import logging
from datetime import time

logger = logging.getLogger(__name__)


class IgnitionEngine:
    """
    Detects volatility ignition signals for aggressive options buying.
    
    Ignition occurs when:
    - Range expansion (current range > 1.8x average)
    - Volume surge (current volume > 2.2x average)
    - Strong directional candle (body > 70% of range)
    - Optimal time window (morning or afternoon session)
    """
    
    def __init__(self):
        """Initialize the Ignition Engine"""
        pass
    
    def compute_ignition_score(self, df: pd.DataFrame) -> dict:
        """
        Compute volatility ignition score from 5-minute candles.
        
        Args:
            df: DataFrame with columns ['open', 'high', 'low', 'close', 'volume']
                Index must be datetime
        
        Returns:
            dict: {
                "ignition_score": int (0-100),
                "range_blast": bool,
                "vol_blast": bool,
                "body_strong": bool,
                "time_ok": bool
            }
        
        Raises:
            ValueError: If DataFrame is invalid or has insufficient data
        """
        try:
            # Validate input
            if df is None or df.empty:
                raise ValueError("DataFrame is empty")
            
            required_cols = ['open', 'high', 'low', 'close', 'volume']
            missing_cols = [col for col in required_cols if col not in df.columns]
            if missing_cols:
                raise ValueError(f"Missing required columns: {missing_cols}")
            
            if len(df) < 11:  # Need at least 11 candles (10 for avg + 1 current)
                raise ValueError(f"Insufficient data: need 11+ candles, got {len(df)}")
            
            # Get last candle
            last_candle = df.iloc[-1]
            
            # === 1. RANGE BLAST ===
            # Calculate average range of last 7 candles (excluding current)
            # Use tail() for robust selection (handles gaps, missing candles)
            recent = df.tail(8).iloc[:-1]  # Last 8, exclude current = 7 candles
            avg_range_7 = (recent['high'] - recent['low']).mean()
            
            # Current candle range
            curr_range = last_candle['high'] - last_candle['low']
            
            # Range blast condition: current > 1.8x average
            range_blast = curr_range > (1.8 * avg_range_7)
            
            # === 2. VOLUME BLAST ===
            # Calculate median volume of last 10 candles (excluding current)
            # Median is better than mean for detecting true volume blasts
            recent_vol = df.tail(11).iloc[:-1]  # Last 11, exclude current = 10 candles
            avg_vol_10 = recent_vol['volume'].median()  # Median > Mean for blast detection
            
            # Volume blast condition: current > 2.2x average
            vol_blast = last_candle['volume'] > (2.2 * avg_vol_10)
            
            # === 3. BODY STRENGTH ===
            # Body percentage = |close - open| / (high - low)
            body = abs(last_candle['close'] - last_candle['open'])
            
            # Avoid division by zero
            if curr_range > 0:
                body_pct = body / curr_range
            else:
                body_pct = 0
            
            # Strong body condition: body > 60% of range
            # 60% catches more valid premium-moving candles (70% too strict)
            body_strong = body_pct > 0.6
            
            # === 4. TIME FILTER ===
            # Check if current candle time is in optimal windows
            # Morning session: 09:20 - 11:40
            # Afternoon session: 13:40 - 14:25
            
            # Default to True - don't block ignition on time parse errors
            time_ok = True
            
            try:
                # Get timestamp from index
                candle_time = df.index[-1].time()
                
                morning_start = time(9, 20)
                morning_end = time(11, 40)
                afternoon_start = time(13, 40)
                afternoon_end = time(14, 25)
                
                time_ok = (
                    (morning_start <= candle_time <= morning_end) or
                    (afternoon_start <= candle_time <= afternoon_end)
                )
            except Exception as e:
                logger.warning(f"Time filter error: {e}. Defaulting to True (don't block).")
                time_ok = True
            
            # === 5. DIRECTION DETECTION ===
            # Determine if ignition is bullish (CALL) or bearish (PUT)
            direction = "CALL" if last_candle['close'] > last_candle['open'] else "PUT"
            
            # === 6. SCORING ===
            score = 0
            
            if range_blast:
                score += 40
            
            if vol_blast:
                score += 25
            
            if body_strong:
                score += 20
            
            if time_ok:
                score += 15
            
            # === 7. RETURN RESULT ===
            result = {
                "ignition_score": score,
                "range_blast": range_blast,
                "vol_blast": vol_blast,
                "body_strong": body_strong,
                "time_ok": time_ok,
                "direction": direction  # CALL or PUT
            }
            
            logger.info(f"Ignition Score: {score}/100 | Direction: {direction} | Range: {range_blast} | Vol: {vol_blast} | Body: {body_strong} | Time: {time_ok}")
            
            return result
            
        except Exception as e:
            logger.error(f"Ignition score computation failed: {e}")
            # Return safe default
            return {
                "ignition_score": 0,
                "range_blast": False,
                "vol_blast": False,
                "body_strong": False,
                "time_ok": False,
                "direction": "UNKNOWN",
                "error": str(e)
            }
