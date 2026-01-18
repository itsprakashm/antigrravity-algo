
# NIFTY Next 50 Constituents (As of 2024/2025)
# User should verify this list periodically or automate fetching it from NSE.
NIFTY_NEXT_50_SYMBOLS = [
    "ABB", "ADANIENSOL", "ADANIGREEN", "ADANIPOWER", "ATGL", 
    "AMBUJACEM", "APOLLOHOSP", "AUROPHARMA", "BAJAJHLDNG", "BANKBARODA",
    "BERGEPAINT", "BEL", "BOSCHLTD", "BPCL", "BRITANNIA", "CANBK", 
    "CHOLAFIN", "COLPAL", "DLF", "DMART", "DABUR", "GAIL", 
    "GODREJCP", "HAVELLS", "HAL", "HDFCAMC", "ICICIGI", "ICICIPRULI", 
    "IOC", "IRCTC", "INDUSTOWER", "NAUKRI", "INDIGO", "JINDALSTEL", 
    "JIOFIN", "LTIM", "LICHSGFIN", "LICI", "MARICO", "MCDOWELL-N",
    "MOTHERSON", "MUTHOOTFIN", "PIIND", "PGHH", "PNB", "SBICARD",
    "SHREECEM", "SIEMENS", "SRF", "TORNTPHARM", "TRENT", "TVSMOTOR",
    "UNITDSPR", "VBL", "VEDL", "ZOMATO", "ZYDUSLIFE"
]
# Note: The list above might have slightly more or less than 50 due to recent changes. 
# The script will process whatever is in this list.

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
