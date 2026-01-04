
import pandas as pd
from datetime import datetime, timedelta, time
import time as time_lib
from auth_angel import AngelAuth
from config import Config
import logging
from api_debug_logger import api_logger

logger = logging.getLogger(__name__)

class DataLoader:
    def __init__(self, angel_auth):
        self.angel_auth = angel_auth

    def fetch_historical_intraday(self, symbol_token, date_str, exchange='NFO'):
        """
        Fetch full day 5-min data for backtesting.
        date_str format: 'YYYY-MM-DD'
        Default exchange is NFO (for futures)
        """
        try:
            smart_api = self.angel_auth.get_instance()
            
            if not smart_api:
                logger.error("Angel API instance not available. Please login first.")
                return pd.DataFrame()
            
            from_time = f"{date_str} 09:15"
            to_time = f"{date_str} 15:30"
            
            params = {
                "exchange": exchange,
                "symboltoken": str(symbol_token),
                "interval": "FIVE_MINUTE",
                "fromdate": from_time,
                "todate": to_time
            }
            
            logger.info(f"Fetching historical data: {params}")
            
            val = smart_api.getCandleData(params)
            
            # Log the API response
            api_logger.log_angel_api_call(
                f'getCandleData_{date_str}', 
                params, 
                val
            )
            
            logger.info(f"API Response status: {val.get('status') if val else 'None'}")
            logger.info(f"API Response message: {val.get('message') if val else 'None'}")
            
            if val and val.get('status'):
                if 'data' in val and val['data']:
                    logger.info(f"Received {len(val['data'])} candles for {date_str}")
                    df = pd.DataFrame(val['data'], columns=['date', 'open', 'high', 'low', 'close', 'volume'])
                    df['date'] = pd.to_datetime(df['date'])
                    df.set_index('date', inplace=True)
                    logger.info(f"DataFrame created with {len(df)} rows")
                    return df
                else:
                    logger.warning(f"No candle data in response for {date_str}")
                    logger.warning(f"Full response: {val}")
                    return pd.DataFrame()
            else:
                error_msg = val.get('message', 'Unknown error') if val else 'No response from API'
                logger.error(f"API returned error for {date_str}: {error_msg}")
                logger.error(f"Full response: {val}")
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"Data Fetch Error for {date_str}: {e}", exc_info=True)
            return pd.DataFrame()
