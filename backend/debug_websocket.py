import json
import os
import time
import logging
from SmartApi.smartWebSocketV2 import SmartWebSocketV2
from auth_angel import AngelAuth
from config import ProductionConfig

# Setup Logging to file and console
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler("websocket_request.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("WS_DEBUG")

def debug_ws():
    logger.info("Starting WebSocket Debug Session")
    
    # Init Auth
    auth = AngelAuth(
        api_key=ProductionConfig.ANGEL_API_KEY,
        client_id=ProductionConfig.ANGEL_CLIENT_ID,
        pin=ProductionConfig.ANGEL_PIN,
        totp_key=ProductionConfig.ANGEL_TOTP_KEY
    )
    
    success, msg = auth.login()
    if not success:
        logger.error(f"Login Failed: {msg}")
        return

    auth_data = auth.auth_data
    jwt_token = auth_data.get('jwtToken')
    feed_token = auth_data.get('feedToken')
    client_code = auth_data.get('clientcode')
    api_key = ProductionConfig.ANGEL_API_KEY

    logger.debug(f"Auth Success. jwtToken: {jwt_token[:10]}... feedToken: {feed_token[:5]}...")

    # NIFTY Futures Token (Hardcoded for testing if DB fails)
    # Most recent NIFTY Futures token as of record (e.g. 5290 or something)
    # In production we get this from DB. Here we use a common one or try to fetch.
    test_tokens = ["26000", "26009", "35000"] # Example tokens (NIFTY/BANKNIFTY common)
    
    ws = SmartWebSocketV2(
        auth_token=jwt_token,
        api_key=api_key,
        client_code=client_code,
        feed_token=feed_token
    )

    def on_data(wsapp, message):
        logger.info(f"📥 RESPONSE RECEIVED: {json.dumps(message, default=str)}")

    def on_open(wsapp):
        logger.info("✅ WEBSOCKET OPENED")
        correlation_id = "debug_123"
        action = 1 # Subscribe
        mode = 1 # LTP
        
        # Request structure
        params = {
            "correlationID": correlation_id,
            "action": action,
            "mode": mode,
            "tokenList": [
                {
                    "exchangeType": 2, # NFO
                    "tokens": test_tokens
                }
            ]
        }
        
        logger.info(f"📤 SENDING REQUEST: {json.dumps(params)}")
        ws.subscribe(correlation_id, mode, params["tokenList"])

    def on_error(wsapp, error):
        logger.error(f"❌ ERROR: {error}")

    def on_close(wsapp, code, msg):
        logger.warning(f"🛑 CLOSED: {code} - {msg}")

    ws.on_data = on_data
    ws.on_open = on_open
    ws.on_error = on_error
    ws.on_close = on_close

    logger.info("Connecting...")
    ws.connect()

if __name__ == "__main__":
    debug_ws()
