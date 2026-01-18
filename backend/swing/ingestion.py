
import sys
import os
import requests
import time
import logging
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta

# Add parent directory to path to import backend modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), '../.env'))

from mysql_service import get_mysql_service
from auth_angel import AngelAuth
from historical_data_service import HistoricalDataService
from swing.config import NIFTY_NEXT_50_SYMBOLS, EXCHANGE, HISTORY_YEARS, INTERVALS, ANGEL_INTERVAL_MAP
from swing.models import SwingModels
from swing.utils import setup_logger, DateChunker

logger = setup_logger()

class SwingIngestionEngine:
    def __init__(self):
        self.db_service = get_mysql_service({
            'host': 'localhost',
            'port': 3306,
            'database': 'algo_trading', # Ensure this matches your actual DB
            'user': 'root',
            'password': '' # Update if needed or rely on defaults if configured elsewhere
        })
        if not self.db_service:
            logger.error("Failed to connect to DB. Exiting.")
            sys.exit(1)

        self.models = SwingModels(self.db_service)
        
        # Initialize Angel Auth
        self.auth = AngelAuth(
            api_key=os.getenv('ANGEL_API_KEY'),
            client_id=os.getenv('ANGEL_CLIENT_ID'),
            pin=os.getenv('ANGEL_PIN'),
            totp_key=os.getenv('ANGEL_TOTP_KEY')
        )
        
        # Login
        success, msg = self.auth.login()
        if not success:
            logger.error(f"Angel Auth Failed: {msg}")
            sys.exit(1)
            
        self.hist_service = HistoricalDataService(self.auth)

    def resolve_tokens(self):
        """Download Scrip Master and Resolve Tokens for Configured Symbols"""
        logger.info("Downloading Angel One Scrip Master...")
        url = "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json"
        
        try:
            resp = requests.get(url)
            if resp.status_code != 200:
                logger.error("Failed to download scrip master")
                return False
                
            data = resp.json()
            logger.info(f"Downloaded {len(data)} scrips. Filtering for NIFTY NEXT 50...")
            
            resolved_count = 0
            
            # Create a lookup map for faster access
            # We want NSE EQ tokens matching our symbols
            # Angel Scrip Master format example: {"token": "1234", "symbol": "ACC-EQ", "name": "ACC", "exch_seg": "NSE", ...}
            
            for item in data:
                if item.get('exch_seg') == 'NSE' and item.get('symbol', '').endswith('-EQ'):
                    name = item.get('name') # e.g., 'ACC'
                    
                    if name in NIFTY_NEXT_50_SYMBOLS:
                        # Found a match
                        self.models.upsert_stock(
                            symbol=name, 
                            exchange='NSE',
                            token=item['token']
                        )
                        resolved_count += 1
            
            logger.info(f"[OK] Resolved and stored metadata for {resolved_count}/{len(NIFTY_NEXT_50_SYMBOLS)} stocks.")
            return True
            
        except Exception as e:
            logger.error(f"Error resolving tokens: {e}")
            return False

    def ingest_data(self):
        """Main Ingestion Loop"""
        
        # 1. Initialize DB tables
        self.models.init_tables()
        
        # 2. Resolve Tokens
        if not self.resolve_tokens():
            logger.error("Token resolution failed. Aborting.")
            return

        # 3. Get List of Stocks
        stocks = self.models.get_all_stocks()
        if not stocks:
            logger.error("No stock metadata found in DB.")
            return

        # 4. Loop Start
        logger.info(f"[START] Starting Ingestion for {len(stocks)} stocks. Range: {HISTORY_YEARS} Years.")
        
        end_date = datetime.now()
        start_date = end_date - relativedelta(years=HISTORY_YEARS)

        for i, stock in enumerate(stocks):
            symbol = stock['symbol']
            token = stock['token']
            
            logger.info(f"[{i+1}/{len(stocks)}] Processing {symbol} (Token: {token})...")
            
            for interval_code, angel_interval_str in ANGEL_INTERVAL_MAP.items():
                logger.info(f"  > Fetching interval: {interval_code} ({angel_interval_str})")
                
                # Split into chunks (1 year max per call safe)
                chunks = DateChunker.get_yearly_chunks(start_date, end_date)
                
                for chunk_start, chunk_end in chunks:
                    try:
                        # Use existing service with built-in rate limiting
                        df = self.hist_service.get_candles(
                            token=token,
                            exchange=EXCHANGE,
                            interval=angel_interval_str,
                            from_date=chunk_start,
                            to_date=chunk_end,
                            use_cache=False # Disable cache for bulk ingestion to store fresh
                        )
                        
                        if df is not None and not df.empty:
                            # Prepare for DB
                            # Expected schema: (symbol, interval, timestamp, open, high, low, close, volume)
                            batch_data = []
                            for index, row in df.iterrows():
                                # index is 'date' (timestamp)
                                batch_data.append((
                                    symbol,
                                    interval_code,
                                    index.to_pydatetime(),
                                    row['open'],
                                    row['high'],
                                    row['low'],
                                    row['close'],
                                    row['volume']
                                ))
                            
                            # Insert Batch
                            count = self.models.insert_candles(batch_data)
                            logger.info(f"    - Saved {count} candles for {chunk_start.date()} to {chunk_end.date()}")

                            # Resample to Weekly (1W) if we just fetched Daily (1D)
                            if interval_code == "1D":
                                try:
                                    logger.info(f"    - Resampling 1D data to 1W...")
                                    # df index is already datetime
                                    df_weekly = df.resample('W-FRI').agg({
                                        'open': 'first',
                                        'high': 'max',
                                        'low': 'min',
                                        'close': 'last',
                                        'volume': 'sum'
                                    }).dropna()

                                    if not df_weekly.empty:
                                        weekly_batch_data = []
                                        for index, row in df_weekly.iterrows():
                                            weekly_batch_data.append((
                                                symbol,
                                                "1W",
                                                index.to_pydatetime(),
                                                row['open'],
                                                row['high'],
                                                row['low'],
                                                row['close'],
                                                row['volume']
                                            ))
                                        
                                        w_count = self.models.insert_candles(weekly_batch_data)
                                        logger.info(f"    - Saved {w_count} Weekly (1W) candles")
                                except Exception as e:
                                    logger.error(f"    [ERROR] Failed to resample/save weekly data: {e}")

                        else:
                            logger.warning(f"    - No data for {chunk_start.date()} to {chunk_end.date()}")
                            
                    except Exception as e:
                        logger.error(f"    [ERROR] Error processing chunk {chunk_start} - {chunk_end} for {symbol}: {e}")
                        # Continue to next chunk even if one fails
                        continue
                        
            # Sleep briefly between stocks (extra safety beyond rate limiter)
            time.sleep(0.5)

        logger.info("[SUCCESS] Full Ingestion Complete!")

if __name__ == "__main__":
    engine = SwingIngestionEngine()
    engine.ingest_data()
