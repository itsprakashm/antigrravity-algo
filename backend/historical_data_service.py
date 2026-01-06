"""
HISTORICAL DATA SERVICE
=======================

REST API service for historical candle data ONLY.

STRICT SEPARATION:
- This service is for HISTORICAL data only
- NO live price fetching
- Used for indicator calculations and backtesting
"""

import logging
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


class HistoricalDataService:
    """
    Service for fetching historical candle data via REST API.
    
    PROHIBITED:
    - Fetching live prices (use WebSocket instead)
    - LTP API calls
    
    ALLOWED:
    - Historical candles for indicator calculation
    - Backtest data
    """
    
    def __init__(self, angel_auth):
        self.auth = angel_auth
        
    def get_candles(
        self, 
        token: str, 
        exchange: str,
        interval: str, 
        from_date: datetime, 
        to_date: datetime
    ) -> Optional[pd.DataFrame]:
        """
        Fetch historical candle data.
        
        Args:
            token: Instrument token
            exchange: Exchange (NSE, NFO, etc.)
            interval: FIVE_MINUTE, FIFTEEN_MINUTE, ONE_DAY, etc.
            from_date: Start datetime
            to_date: End datetime
            
        Returns:
            DataFrame with OHLCV data or None
            
        Rate Limit: 3 req/sec, 180 req/min, 5000 req/hour
        """
        try:
            params = {
                "exchange": exchange,
                "symboltoken": token,
                "interval": interval,
                "fromdate": from_date.strftime('%Y-%m-%d %H:%M'),
                "todate": to_date.strftime('%Y-%m-%d %H:%M')
            }
            
            logger.debug(f"📊 Fetching historical candles: {token} {interval}")
            
            response = self.auth.get_instance().getCandleData(params)
            
            if response and response.get('data'):
                df = pd.DataFrame(
                    response['data'], 
                    columns=['date', 'open', 'high', 'low', 'close', 'volume']
                )
                df['date'] = pd.to_datetime(df['date'])
                df.set_index('date', inplace=True)
                
                # Sanitize data (handle None/NaN)
                numeric_cols = ['open', 'high', 'low', 'close', 'volume']
                for col in numeric_cols:
                    if col in df.columns:
                        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
                
                logger.debug(f"✅ Fetched {len(df)} candles")
                return df
            else:
                logger.warning(f"⚠️ No data returned for {token}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Candle data fetch failed: {e}", exc_info=True)
            return None
            
    def get_5m_and_15m_data(
        self, 
        token: str, 
        exchange: str,
        days_back: int = 5
    ) -> Tuple[Optional[pd.DataFrame], Optional[pd.DataFrame]]:
        """
        Convenience method to fetch both 5m and 15m data.
        
        Used for signal generation.
        
        Returns:
            (df_5m, df_15m) tuple
        """
        now = datetime.now()
        from_date = now - timedelta(days=days_back)
        
        # Fetch 5m data
        df_5m = self.get_candles(token, exchange, "FIVE_MINUTE", from_date, now)
        
        # Resample to 15m (more efficient than separate API call)
        df_15m = None
        if df_5m is not None and len(df_5m) > 0:
            df_15m = df_5m.resample('15min').agg({
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum'
            }).dropna()
            
        return df_5m, df_15m
        
    def get_daily_candle(
        self,
        token: str,
        exchange: str,
        target_date: datetime
    ) -> Optional[dict]:
        """
        Get single day candle (for pivot point calculation).
        
        Returns:
            Dict with 'open', 'high', 'low', 'close' or None
        """
        from_date = target_date.replace(hour=9, minute=15)
        to_date = target_date.replace(hour=15, minute=30)
        
        df = self.get_candles(token, exchange, "ONE_DAY", from_date, to_date)
        
        if df is not None and len(df) > 0:
            candle = df.iloc[-1]
            return {
                'open': float(candle['open']),
                'high': float(candle['high']),
                'low': float(candle['low']),
                'close': float(candle['close'])
            }
        return None
