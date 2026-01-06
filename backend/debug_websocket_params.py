import logging
import json
import time
import sys
from flask import Flask
from config import Config
from auth_angel import AngelAuth
from SmartApi.smartWebSocketV2 import SmartWebSocketV2

# Clean logging
logging.basicConfig(level=logging.ERROR) # Suppress info
logger = logging.getLogger("DebugSender")
logger.setLevel(logging.INFO)

app = Flask(__name__)
app.config.from_object(Config)

def send_and_get_response():
    # 1. Load Payload
    try:
        with open("final_ws_payload.json", "r") as f:
            payload = json.load(f)
    except FileNotFoundError:
        print("Payload file not found.")
        return

    print("--- REQUEST PAYLOAD ---")
    print(json.dumps(payload, indent=2))
    print("-----------------------")

    # 2. Login
    angel_auth = AngelAuth(
        app.config['ANGEL_API_KEY'],
        app.config['ANGEL_CLIENT_ID'],
        app.config['ANGEL_PIN'],
        app.config['ANGEL_TOTP_KEY']
    )
    success, msg = angel_auth.login()
    if not success:
        print(f"Login Failed: {msg}")
        return

    auth_token = angel_auth.auth_data['jwtToken']
    api_key = app.config['ANGEL_API_KEY']
    client_code = angel_auth.auth_data['clientcode']
    feed_token = angel_auth.auth_data['feedToken']

    # 3. Connect & Send
    ws = SmartWebSocketV2(auth_token, api_key, client_code, feed_token)
    
    def on_open(wsapp):
        print("\nWebSocket Connected. Sending Payload...")
        # Extract params from payload to pass to SDK method
        # SDK: subscribe(correlation_id, mode, token_list)
        p = payload['params']
        ws.subscribe(payload['correlationID'], p['mode'], p['tokenList'])
        
    def on_data(wsapp, message):
        print("\n--- RESPONSE RECEIVED ---")
        # SDK returns python dict
        print(message)
        
        # Check if it is a real tick (ltp check)
        if 'last_traded_price' in message:
             # We got at least one price, we can stop for this demo
             # But let's wait a bit to see if we get different tokens
             pass
        
    def on_error(wsapp, error):
        print(f"Error: {error}")
        
    ws.on_open = on_open
    ws.on_data = on_data
    ws.on_error = on_error
    
    ws.connect()
    
    # Run for 10 seconds to capture responses for multiple tokens
    try:
        time.sleep(10)
    except KeyboardInterrupt:
        pass
    
    print("\nTest Finished.")
    sys.exit(0)

if __name__ == "__main__":
    send_and_get_response()
