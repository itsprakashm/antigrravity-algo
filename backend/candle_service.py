
import pandas as pd
import threading
import logging
from datetime import datetime, timedelta
import time
import pytz

logger = logging.getLogger(__name__)

class CandleService:
    """
    Hybrid Candle Service
    ---------------------
    Maintains a local 'Source of Truth' for candle data.
    1. Initializes with Historical API data (Backfill).
    2. Updates in real-time using WebSocket ticks (Forward-fill).
    
    This eliminates API rate limits and provides instant signal availability.
    """
    
    def __init__(self, historical_service, instrument_config=None, mysql_db=None):
        self.historical_service = historical_service
        self.instrument_config = instrument_config or {}
        self.mysql_db = mysql_db  # Inject MySQL Service
        
        # Data Structure:
        # { 'NIFTY': { '5m': DataFrame, '15m': DataFrame, 'current_5m': dict, 'current_15m': dict } }
        self.data = {} 
        self._lock = threading.RLock()
        
        self.ist = pytz.timezone('Asia/Kolkata')
        
    def initialize_symbol(self, symbol, token, exchange='NSE'):
        """
        Fetch initial backfill data for a symbol.
        1. Try to load from DB.
        2. Fetch missing gap from API.
        """
        logger.info(f"🕯️ Initializing Candle Service for {symbol} ({exchange})")
        
        with self._lock:
            # Initialize structure
            self.data[symbol] = {
                'token': token,
                'exchange': exchange,
                '5m': pd.DataFrame(),
                '15m': pd.DataFrame(),
                'last_tick_time': None,
                # Running candles (partial)
                'running_5m': None, 
                'running_15m': None 
            }
            
            # --- 5 MINUTE INIT ---
            self._init_timeframe(symbol, token, exchange, '5m', 'FIVE_MINUTE')

            # --- 15 MINUTE INIT ---
            self._init_timeframe(symbol, token, exchange, '15m', 'FIFTEEN_MINUTE')

    def _init_timeframe(self, symbol, token, exchange, key, api_interval):
        """Helper to initialize specific timeframe with DB + Gap Fill"""
        try:
            db_candles = []
            last_timestamp = None
            
            # 1. Try Load from DB
            if self.mysql_db:
                db_candles = self.mysql_db.get_recent_candles(symbol, key, days=5)
                if db_candles:
                    logger.info(f"💾 Loaded {len(db_candles)} {key} candles from DB for {symbol}")
                    last_timestamp = db_candles[-1]['timestamp']
            
            # 2. Determine Fetch Range
            to_date = datetime.now(self.ist)
            
            if last_timestamp:
                # We have DB data, fetch only the GAP
                # Last candle was at X, start fetching from X + 1 minute (handling overlapping safely)
                from_date = last_timestamp # API handles overlapping logic usually
                logger.info(f"🔄 Fetching {symbol} {key} GAP from {from_date} to {to_date}")
            else:
                # No data, fetch full 5 days
                from_date = to_date - timedelta(days=5)
                logger.info(f"🔄 Fetching FULL {symbol} {key} history (5 days)")

            # 3. Fetch from API (If gap > 5 mins)
            # Avoid fetching if gap is tiny (e.g. just restarted in 1 min)
            should_fetch = True
            if last_timestamp:
                gap = (to_date.replace(tzinfo=None) - last_timestamp).total_seconds() / 60
                if gap < 5: 
                    should_fetch = False
                    logger.info(f"✅ Gap too small ({gap:.1f}m), skipping API fetch")

            api_df = None
            if should_fetch:
                try:
                    api_df = self.historical_service.get_candles(
                        token, exchange, api_interval, from_date, to_date, 
                        use_cache=False, retry_on_empty=True # Retry logic active
                    )
                except Exception as e:
                    logger.error(f"❌ API Fetch failed for {symbol} {key}: {e}")

            # 4. Merge and Save
            final_df = pd.DataFrame()
            
            # Convert DB list to DF
            if db_candles:
                db_df = pd.DataFrame(db_candles)
                db_df['date'] = pd.to_datetime(db_df['timestamp'])
                db_df.set_index('date', inplace=False) # Keep date column for merge consistency
                # Ensure columns match standard format
                if 'timestamp' in db_df.columns:
                    db_df['date'] = db_df['timestamp'] # Map timestamp to date
                final_df = db_df
            
            # Merge API data
            if api_df is not None and not api_df.empty:
                logger.info(f"📥 Fetched {len(api_df)} new candles from API")
                
                # SAVE TO DB (The Gap Fill)
                if self.mysql_db:
                    self._save_bulk_to_db(symbol, token, key, api_df)
                
                # Merge
                if not final_df.empty:
                    # Align columns
                    api_df['timestamp'] = api_df.index
                    # Concat
                    final_df = pd.concat([final_df, api_df], ignore_index=True)
                    # Deduplicate
                    final_df['date'] = pd.to_datetime(final_df['date'])
                    final_df.drop_duplicates(subset=['date'], keep='last', inplace=True)
                else:
                    final_df = api_df
            
            # Store in Memory
            if not final_df.empty:
                # Standardize columns for the app usage
                if 'date' not in final_df.columns and 'timestamp' in final_df.columns:
                     final_df['date'] = final_df['timestamp']
                     
                self.data[symbol][key] = final_df
                logger.info(f"✅ Final {key} dataset for {symbol}: {len(final_df)} candles")
            else:
                logger.warning(f"⚠️ No data available for {symbol} {key}")

        except Exception as e:
             logger.error(f"❌ Error initializing {key} for {symbol}: {e}", exc_info=True)

    def _save_bulk_to_db(self, symbol, token, key, df):
        """Helper to save a dataframe of candles to DB"""
        try:
            count = 0
            for index, row in df.iterrows():
                data = {
                    'timestamp': index if isinstance(index, datetime) else row.get('date'),
                    'symbol': symbol,
                    'token': token,
                    'open': row['open'],
                    'high': row['high'],
                    'low': row['low'],
                    'close': row['close'],
                    'volume': row['volume'],
                    'oi': row.get('oi', 0),
                    'vwap': row.get('vwap', 0)
                }
                self.mysql_db.store_candle(key, data)
                count += 1
            logger.info(f"💾 Saved {count} candles to DB for {symbol} {key}")
        except Exception as e:
            logger.error(f"❌ Failed to save bulk candles: {e}")

    def on_tick(self, token, price, volume=0):
        """
        Process a new tick update from WebSocket.
        Updates running candles and closes them if interval boundaries are crossed.
        """
        symbol = self._get_symbol_by_token(token)
        if not symbol:
            return # Not tracking this token for candles

        now = datetime.now(self.ist)
        # Round down to seconds for clean timestamps
        now = now.replace(microsecond=0)

        with self._lock:
            # Update 5m Candle
            self._update_candle(symbol, '5m', 'running_5m', 5, now, price, volume)
            
            # Update 15m Candle
            self._update_candle(symbol, '15m', 'running_15m', 15, now, price, volume)
            
            self.data[symbol]['last_tick_time'] = now

    def _get_symbol_by_token(self, token):
        for sym, data in self.data.items():
            if str(data['token']) == str(token):
                return sym
        return None

    def _update_candle(self, symbol, df_key, running_key, interval_minutes, timestamp, price, volume):
        """Generic logic to update or close a candle"""
        store = self.data[symbol]
        running = store[running_key]
        
        # Calculate the "expected" start time of the candle this timestamp belongs to
        # e.g., 09:17:30 belongs to 09:15:00 for a 5m interval
        # Formula: time - (time.minute % interval)
        minute_floor = timestamp.minute - (timestamp.minute % interval_minutes)
        candle_start_time = timestamp.replace(minute=minute_floor, second=0)
        
        # CHECK 1: Start new candle if none exists
        if running is None:
            self._start_new_candle(symbol, running_key, candle_start_time, price, volume)
            return

        # CHECK 2: Detect Candle Closure (New tick belongs to a FUTURE candle)
        # If the calculated start time > running candle's start time, the old one is done.
        running_start_time = running['date']
        
        if candle_start_time > running_start_time:
            # 1. Close the old candle (Push to DataFrame)
            self._close_candle(symbol, df_key, running)
            
            # 2. Start the new candle
            self._start_new_candle(symbol, running_key, candle_start_time, price, volume)
            
        else:
            # CHECK 3: Update existing candle (High/Low/Close/Vol)
            running['high'] = max(running['high'], price)
            running['low'] = min(running['low'], price)
            running['close'] = price
            running['volume'] += volume # Accumulate volume
            
            # Log periodic updates (optional, detailed debug)
            # logger.debug(f"Tick {symbol} {interval_minutes}m: {price}")

    def _start_new_candle(self, symbol, running_key, start_time, price, volume):
        """Create a new dict for the growing candle"""
        self.data[symbol][running_key] = {
            'date': start_time,
            'open': price,
            'high': price,
            'low': price,
            'close': price,
            'volume': volume
        }
        # logger.debug(f"🕯️ New {running_key} candle started for {symbol} at {start_time}")

    def _close_candle(self, symbol, df_key, candle_data):
        """Append closed candle to DataFrame AND Save to DB"""
        df = self.data[symbol][df_key]
        
        # Convert dict to DataFrame row
        new_row = pd.DataFrame([candle_data])
        
        # Concat and dedup
        if not df.empty:
            df = pd.concat([df, new_row], ignore_index=True)
            # Deduplicate by date just in case
            df.drop_duplicates(subset=['date'], keep='last', inplace=True)
        else:
            df = new_row
            
        # Keep only last ~500 candles to save memory
        if len(df) > 500:
            df = df.tail(500)
            
        self.data[symbol][df_key] = df
        
        # --- PERSISTENCE ---
        if self.mysql_db:
            try:
                # Prepare data for DB
                db_data = {
                    'timestamp': candle_data['date'],
                    'symbol': symbol,
                    'token': self.data[symbol]['token'],
                    'open': candle_data['open'],
                    'high': candle_data['high'],
                    'low': candle_data['low'],
                    'close': candle_data['close'],
                    'volume': candle_data['volume'],
                    'oi': 0, # Not tracking OI in simplified candle yet
                    'vwap': 0
                }
                self.mysql_db.store_candle(df_key, db_data)
                logger.info(f"🧱 Closed & Saved {df_key} candle for {symbol} at {candle_data['date']}")
            except Exception as e:
                logger.error(f"❌ Failed to save closed candle to DB: {e}")
        else:
            logger.info(f"🧱 Closed {df_key} candle for {symbol} at {candle_data['date']} (Mem Only)")

    def get_candles(self, symbol, interval):
        """
        Public API to fetch latest dataframe.
        Returns COPY of dataframe to ensure thread safety during analysis.
        """
        with self._lock:
            if symbol not in self.data:
                return None
                
            key = '5m' if interval == 'FIVE_MINUTE' else '15m'
            
            df = self.data[symbol][key]
            return df.copy() if not df.empty else None
            
