"""
HISTORICAL DATA SERVICE
=======================

REST API service for historical candle data ONLY.

STRICT SEPARATION:
- This service is for HISTORICAL data only
- NO live price fetching
- Used for indicator calculations and backtesting

RATE LIMITING:
- Integrated rate limiter to prevent "Access denied" errors
- Caching to reduce API calls
- Exponential backoff on failures
"""

import logging
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, Tuple
from rate_limiter import get_historical_api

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
        self.api = get_historical_api()  # Rate-limited API wrapper
        
    def get_candles(
        self, 
        token: str, 
        exchange: str,
        interval: str, 
        from_date: datetime, 
        to_date: datetime,
        use_cache: bool = True,
        retry_on_empty: bool = False  # New parameter to enable aggressive retry
    ) -> Optional[pd.DataFrame]:
        """
        Fetch historical candle data with rate limiting and caching.
        
        Args:
            token: Instrument token
            exchange: Exchange (NSE, NFO, etc.)
            interval: FIVE_MINUTE, FIFTEEN_MINUTE, ONE_DAY, etc.
            from_date: Start datetime
            to_date: End datetime
            use_cache: Whether to use cached data (default: True)
            retry_on_empty: If True, waits 2 mins and retries if API returns no data (useful for startup)
            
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
            
            logger.info("=" * 70)
            logger.info(f"📊 HISTORICAL DATA API REQUEST")
            logger.info(f"   Request Body (Params): {params}")  # Added full params log
            logger.info("=" * 70)
            
            # Use rate-limited API call
            def _fetch():
                return self.auth.get_instance().getCandleData(params)
            
            # Initial Fetch
            response = self.api.call(_fetch, use_cache=use_cache, max_retries=3)
            
            logger.info(f"📥 HISTORICAL DATA API RESPONSE:")
            logger.info(f"   Response Body: {response}")  # Added full response log
            logger.info("=" * 70)
            
            # RETRY LOGIC (User Requested: "wait 2 min then hit the api again")
            if (not response or not response.get('data')) and retry_on_empty:
                logger.warning(f"⚠️ Empty/Null data for {token} {interval}. Waiting 2 minutes before RETRY...")
                import time
                time.sleep(120)  # Wait 2 minutes
                logger.info(f"🔄 Retrying fetch for {token} {interval}...")
                response = self.api.call(_fetch, use_cache=False, max_retries=3)  # Disable cache for retry
            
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
                
                logger.info(f"✅ Successfully processed {len(df)} {interval} candles for token {token}")
                return df
            else:
                logger.warning(f"⚠️ No data returned for token {token} {interval} even after retry - Response: {response}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Candle data fetch failed for token {token}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None
            
    def get_5m_and_15m_data(
        self, 
        token: str, 
        exchange: str,
        days_back: int = 7  # Increased to 7 to safely cover weekends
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
