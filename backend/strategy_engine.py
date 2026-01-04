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

    def check_entry_signal(self, df_5m, df_15m, symbol):
        """
        Signal Generation (FUTURES ONLY)
        Returns: (signal, reasons)
        - Trend (Supertrend)
        - Volume Expansion
        - RSI (Avoid Extremes)
        """
        reasons = {}
        try:
            if len(df_5m) < 30 or len(df_15m) < 10:
                reasons['data_length'] = f"Insufficient data: 5m={len(df_5m)}, 15m={len(df_15m)} (min 5m=30, 15m=10 required)"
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
                
            # 2. Volume Expansion (Current Volume > SMA 20)
            vol = last_5m['volume']
            vol_sma = last_5m['vol_sma']
            
            reasons['volume_expansion'] = {
                'volume': float(vol),
                'vol_sma': float(vol_sma),
                'status': 'PASS' if vol > vol_sma else 'FAIL'
            }
            
            if vol <= vol_sma:
                return None, reasons

            # 3. RSI Filter (Avoid 70 / 30 zones)
            rsi = last_5m['rsi']
            reasons['rsi_filter'] = {
                'rsi': float(rsi),
                'status': 'PASS' if 30 < rsi < 70 else 'FAIL'
            }
            
            if trend_5m == 1: # Bullish
                if 30 < rsi < 70:
                    return 'BUY', reasons
            
            elif trend_5m == -1: # Bearish
                if 30 < rsi < 70:
                    return 'SELL', reasons
                        
            return None, reasons
        except Exception as e:
            logger.error(f"Signal Check Error: {e}")
            reasons['error'] = str(e)
            return None, reasons

    def check_greeks(self, delta):
        """
        Greeks Filter: Delta in [0.4, 0.6]
        """
        try:
            # Absolute delta check
            if 0.4 <= abs(delta) <= 0.6:
                return True
            return False
        except:
            return False

    def check_exit_condition(self, position, current_price, current_time, time_exit_str="15:15"):
        """
        Centralized Exit Logic for Live and Backtest.
        position: dict with 'side', 'entry', 'sl', 'target', 'trailing_sl'
        """
        reason = None
        exit_price = None
        
        # 1. TIME EXIT
        exit_time = datetime.strptime(time_exit_str, "%H:%M").time()
        if current_time.time() >= exit_time:
            return True, current_price, 'TIME_EXIT'
            
        side = position['side']
        sl = position['sl']
        target = position['target']
        trailing_sl = position.get('trailing_sl', None)
        
        # 2. STOP LOSS / TRAILING SL
        if side == 'BUY':
            # Check Hard SL or Trailing SL
            effective_sl = max(sl, trailing_sl) if trailing_sl else sl
            if current_price <= effective_sl:
                return True, effective_sl, 'SL_HIT'
            # Check Target
            if target and current_price >= target:
                return True, current_price, 'TARGET_HIT'
                
        elif side == 'SELL':
            effective_sl = min(sl, trailing_sl) if trailing_sl else sl
            if current_price >= effective_sl:
                return True, effective_sl, 'SL_HIT'
            if target and current_price <= target:
                return True, current_price, 'TARGET_HIT'
                
        return False, None, None

    def update_trailing_sl(self, position, current_price):
        """
        updates trailing SL based on price movement.
        """
        side = position['side']
        entry = position['entry']
        current_sl = position.get('trailing_sl', position['sl'])
        
        # Simple Trailing: Lock profit for every 1% move? 
        # Or Supertrend based trailing?
        # User Req: "Trailing SL locks profit progressively"
        
        # Implementation: Standard Fixed Step Trailing
        # If price moves X points in favor, move SL by X points.
        
        step = entry * 0.005 # 0.5% Step
        
        if side == 'BUY':
            if current_price > entry + step:
                # If we are in profit
                new_sl = current_price - step # Keep SL at 0.5% distance
                if new_sl > current_sl:
                    return new_sl
                    
        elif side == 'SELL':
            if current_price < entry - step:
                new_sl = current_price + step
                if new_sl < current_sl:
                    return new_sl
                    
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
