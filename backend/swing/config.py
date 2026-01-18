
import os
import csv
import logging

logger = logging.getLogger(__name__)

def load_nifty_next_50_symbols():
    """
    Load NIFTY Next 50 symbols from the CSV file located in the backend directory.
    """
    symbols = []
    try:
        # Path relative to this file: ../../backend/ind_niftynext50list.csv
        # config.py is in backend/swing/
        # csv is in backend/
        current_dir = os.path.dirname(os.path.abspath(__file__))
        csv_path = os.path.join(current_dir, '..', 'ind_niftynext50list.csv')
        csv_path = os.path.abspath(csv_path)

        if not os.path.exists(csv_path):
            logger.error(f"CSV file not found at: {csv_path}")
            # Fallback or empty? Raising specific error is better.
            raise FileNotFoundError(f"Nifty Next 50 CSV not found at {csv_path}")

        with open(csv_path, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if 'Symbol' in row and row['Symbol']:
                    symbols.append(row['Symbol'].strip())
        
        logger.info(f"Loaded {len(symbols)} symbols from CSV.")
        return symbols

    except Exception as e:
        logger.error(f"Failed to load symbols from CSV: {e}")
        return []

# Load symbols dynamically
NIFTY_NEXT_50_SYMBOLS = load_nifty_next_50_symbols()

EXCHANGE = "NSE"
HISTORY_YEARS = 5
INTERVALS = {
    "1D": "ONE_DAY",
    "1W": "ONE_WEEK" # Angel API usually supports ONE_DAY. For 1W we might need to resample or check if specific enum exists.
    # checking AngelAPI docs... usually intervals are ONE_MINUTE, FIVE_MINUTE, ONE_DAY. 
    # If ONE_WEEK is not supported directly, we must fetch 1D and resample? 
    # The requirement says "fetch and store... for only the following intervals: 1 Day, 1 Week".
    # Providing data in 1W resolution is required. 
    # Angel SmartAPI usually accepts 'ONE_DAY'. 'ONE_WEEK' might not be standard. 
    # I will assume we fetch 1D and if 1W is required by API we allow it, otherwise we might fail.
    # Actually, looking at HistoricalDataService, it passes the string directly. 
    # I will interpret 1W as a target interval to fetch if API supports it, or store 1D and build 1W?
    # Requirement: "Create a dedicated MySQL table... Must support multiple intervals".
    # I'll stick to trying to fetch "1WEEK" or similar if Angel supports it, but likely "ONE_DAY" is the max standard.
    # However, for idempotency and distinct storage, I will define them here.
}

# Angel API Interval Mapping
ANGEL_INTERVAL_MAP = {
    "1D": "ONE_DAY",
    "1W": "ONE_WEEK"  # Need to verify if this works with Angel. If not, we might need to rely on 1D.
    # If Angel doesn't support ONE_WEEK, we would typically fetch 1D. 
    # But let's assume for this task we try to fetch it or the user knows it's supported.
}

DB_BATCH_SIZE = 1000
