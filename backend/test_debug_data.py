
from auth_angel import AngelAuth
from data_loader import DataLoader
from config import Config
import logging
import sys

# Setup Logging to Console
logging.basicConfig(level=logging.INFO, stream=sys.stdout)
logger = logging.getLogger('debug_test')

# Init Auth
print("Initializing Auth with Config...")
auth = AngelAuth(
    Config.ANGEL_API_KEY,
    Config.ANGEL_CLIENT_ID,
    Config.ANGEL_PIN,
    Config.ANGEL_TOTP_KEY
)

print(f"API Key present: {bool(Config.ANGEL_API_KEY)}")
print(f"Client ID present: {bool(Config.ANGEL_CLIENT_ID)}")

smart_api = auth.get_instance()

if not smart_api:
    print("❌ Failed to get SmartAPI instance")
else:
    print("✅ SmartAPI Instance created")
    
    # Test Data Fetch
    loader = DataLoader(auth)
    
    # Token for BANKNIFTY from Config (or hardcoded known future token)
    # Config has '99926009' for BANKNIFTY which looks like an Index token, not Futures
    # Backtest engine says: "Token passed here MUST be the FUTURES token"
    # But let's test with what Config has.
    
    token = Config.INSTRUMENTS['BANKNIFTY']['token']
    exchange = Config.INSTRUMENTS['BANKNIFTY']['exchange']
    
    print(f"\nAttempting to fetch data for token {token} ({exchange}) on 2026-01-01...")
    df = loader.fetch_historical_intraday(token, '2026-01-01', exchange=exchange)
    
    if df.empty:
        print("❌ Data Frame is EMPTY")
    else:
        print(f"✅ Received {len(df)} rows")
        print(df.head())
