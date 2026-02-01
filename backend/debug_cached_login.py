
import logging
import os
import sys
from config import Config
from auth_angel import AngelAuth

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("DebugCachedLogin")

def test_cached_login():
    logger.info("="*60)
    logger.info("DEBUG: TESTING CACHED SESSION RE-USE")
    logger.info("="*60)
    
    # 1. Check if token file exists
    if not os.path.exists("angel_tokens.json"):
        logger.error("❌ angel_tokens.json DOES NOT EXIST. Run perform_login.py first.")
        return

    # 2. Init Auth
    logger.info("[1] Initializing AngelAuth...")
    auth = AngelAuth(Config.ANGEL_API_KEY, Config.ANGEL_CLIENT_ID, Config.ANGEL_PIN, Config.ANGEL_TOTP_KEY)
    
    # 3. Trigger Login (Should use cache)
    logger.info("[2] Calling auth.login() - Expecting 'Logged in via Cache'")
    success, msg = auth.login()
    
    logger.info(f"    Result: Success={success}, Msg='{msg}'")
    
    if not success or "Cache" not in msg:
        logger.warning("⚠️ Did not use cache or login failed.")
        
    # 4. Try an API Call (Get Profile)
    logger.info("\n[3] Testing API Call (getProfile)")
    try:
        # We need the refresh token from auth_data to call getProfile? 
        # Actually getProfile usually takes refresh token as arg in some SDKs, or just uses internal state.
        # auth.login already calls getProfile to verify.
        # Let's try getCandleData since that's what's failing.
        
        params = {
            "exchange": "NSE",
            "symboltoken": "99926000", # NIFTY
            "interval": "ONE_DAY",
            "fromdate": "2024-01-01 09:15",
            "todate": "2024-01-02 15:30"
        }
        
        data = auth.get_instance().getCandleData(params)
        logger.info(f"    Candle Data Response: {data}")
        
        if data and data.get('status'): # SDK usually returns dict with boolean status
             logger.info("✅ API Call Successful")
        elif data and data.get('success'):
             logger.info("✅ API Call Successful") 
        elif data is None:
             logger.error("❌ API Call Returned None")
        else:
             logger.error(f"❌ API Call Failed: {data}")

    except Exception as e:
        logger.error(f"❌ API Call Exception: {e}")

if __name__ == "__main__":
    test_cached_login()
