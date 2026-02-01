
import logging
import json
import time
import sys
from SmartApi.smartWebSocketV2 import SmartWebSocketV2
from auth_angel import AngelAuth
from config import Config

# Configure logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def verify_ws():
    print("="*60)
    print("STANDALONE WEBSOCKET VERIFICATION")
    print("="*60)

    # 1. Load Tokens
    try:
        with open('angel_tokens.json', 'r') as f:
            tokens = json.load(f)
            jwt_token = tokens.get('jwtToken')
            feed_token = tokens.get('feedToken')
            client_code = tokens.get('clientcode')
            
            print(f"✅ Loaded tokens for {client_code}")
            print(f"   Feed Token: {feed_token[:10]}...")
            print(f"   JWT Token: {jwt_token[:10]}...")
    except Exception as e:
        print(f"❌ Failed to load tokens: {e}")
        return

    # 2. Setup Callbacks
    def on_open(wsapp):
        print("✅ WebSocket Opened! Connection Successful.")

    def on_data(wsapp, message):
        print(f"📥 Data Received: {str(message)[:100]}...")

    def on_error(wsapp, error):
        print(f"❌ WebSocket Error: {error}")

    def on_close(wsapp, code, msg):
        print(f"⚠️ WebSocket Closed: {code} - {msg}")

    # 3. Connection
    try:
        print("\nConnecting to Angel One WebSocket...")
        sws = SmartWebSocketV2(
            auth_token=jwt_token,
            api_key=Config.ANGEL_API_KEY,
            client_code=client_code,
            feed_token=feed_token
        )
        
        sws.on_open = on_open
        sws.on_data = on_data
        sws.on_error = on_error
        sws.on_close = on_close
        
        sws.connect()
        
    except Exception as e:
        print(f"❌ Connection Exception: {e}")

if __name__ == "__main__":
    verify_ws()
