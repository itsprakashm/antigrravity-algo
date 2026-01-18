import sys
import os
import logging
from datetime import datetime

# Add backend to path
sys.path.append(os.path.join(os.getcwd(), 'backend'))

from backend.app import app
from backend.auth_angel import AngelAuth
from backend.vix_service import VIXService
from backend.config import Config
from backend.websocket_price_service import WebSocketPriceService

# Configure Logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

class MockSocketIO:
    def emit(self, event, data):
        logger.info(f"Socket Emit: {event} -> {data}")

class MockMarketAnalysis:
    pass # Not needed for VIX

class MockAtmService:
    def calculate_atm_strike(self, price, symbol):
        return 0

class MockInstrumentResolver:
    def get_futures_token(self, symbol):
        return None
    def get_current_expiry(self, symbol):
        return None

def test_vix_data():
    logger.info("Starting VIX Data Test...")
    
    # 0. Mock Context
    ctx = app.app_context()
    ctx.push()

    # 1. Initialize Auth
    logger.info("Initializing Authentication...")
    auth = AngelAuth(
        api_key=Config.ANGEL_API_KEY,
        client_id=Config.ANGEL_CLIENT_ID,
        pin=Config.ANGEL_PIN,
        totp_key=Config.ANGEL_TOTP_KEY
    )
    
    success, msg = auth.login()
    if not success:
        logger.error(f"Login Failed: {msg}")
        return
        
    # 2. Check if Token exists first using SmartAPI (Manual check)
    vix_token = VIXService.INDIA_VIX_TOKEN
    instrument_found = False
    
    # 3. Initialize WS Service (for real-time fetch simulation if we were running full)
    # But for a quick test, let's try WS connect briefly or assume auth is good.
    # We will instantiate VIXService.
    # Note: VIXService relies on WS for real-time, but has no REST fallback in `get_vix`
    # EXCEPT: It returns ERROR if WS data is missing.
    
    # WAIT! The current implementation of `get_vix` ONLY tries WS cache or Local Cache. 
    # It does NOT have a REST API synchronous fallback if WS is not running in this script.
    # However, we can TRY to fetch the LTP of VIX using the REST API manually here to verify the token is valid.
    
    logger.info(f"Checking VIX Token: {vix_token} via REST API (LTP Check)...")
    try:
        # LTP Data Params
        # India VIX is usually "NSE" exchange, symbol "INDIA VIX" or similar.
        # Exchange for Indices in Angel might be "NSE" (CM).
        
        # Method 1: GetLTP
        params = {
            "exchange": "NSE",
            "symboltoken": vix_token,
            "symbol": "INDIA VIX"
        }
        ltp_response = auth.get_instance().ltpData("NSE", "INDIA VIX", vix_token)
        
        logger.info(f"REST API LTP Response: {ltp_response}")
        
        if ltp_response and ltp_response.get('status') and ltp_response.get('data'):
             logger.info(f"✅ VIX Data IS available via API. Value: {ltp_response['data']['ltp']}")
        else:
             logger.warning("⚠️ VIX Data NOT available via API. Token might be wrong or market closed?")
             
    except Exception as e:
        logger.error(f"REST API Check Failed: {e}")

    # 4. Check WebSocket Subscription logic (Mocked)
    logger.info("Initializing Services for VIX Service Logic Check...")
    
    # Needs valid mocks
    socketio = MockSocketIO()
    resolver = MockInstrumentResolver()
    atm = MockAtmService()
    
    ws_service = WebSocketPriceService(auth, socketio, app.config, resolver, atm)
    vix_service = VIXService(ws_service, auth)
    
    # Simulate a price update arriving at WS
    logger.info("Simulating Incoming WS Data for VIX...")
    ws_service._on_data(None, {
        'token': vix_token,
        'ltp': '1350', # 13.50 * 100
        'last_traded_price': '1350' 
    })
    
    # Check VIX Service Get
    result = vix_service.get_vix()
    logger.info(f"VIX Service Result (Simulated): {result}")
    
    if result.get('status') == 'OK' and result.get('vix') == 13.5:
        logger.info("✅ VIX Service Logic is Correct.")
    else:
        logger.error("❌ VIX Service Logic Failed on Simulation.")

if __name__ == "__main__":
    test_vix_data()
