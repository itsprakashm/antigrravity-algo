
import logging
import time
import requests
import sys
import os
from datetime import datetime

# Configure logging to stdout
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

BASE_URL = "http://localhost:5000"

def check_health():
    print("\n--- 1. Checking Backend Health ---")
    try:
        resp = requests.get(f"{BASE_URL}/health", timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            print(f"✅ Backend Online. Mode: {data.get('mode')}")
            print(f"   WS Connected (Server View): {data.get('ws_connected')}")
            return data.get('ws_connected')
        else:
            print(f"❌ Backend Error: {resp.status_code}")
            return False
    except Exception as e:
        print(f"❌ Backend Unreachable: {e}")
        return False

def check_telegram():
    print("\n--- 2. Checking Telegram Config ---")
    # We can't easily trigger a message without a trade, but we can verify config is loaded
    # by checking if the app starts without env errors (which we did).
    # Let's try to verify if the 'test_telegram.py' script works.
    try:
        print("Running test_telegram.py...")
        result = os.system("python test_telegram.py")
        if result == 0:
            print("✅ Telegram Test Script executed successfully (check your phone)")
        else:
            print("❌ Telegram Test Script failed")
    except Exception as e:
        print(f"❌ Error running telegram test: {e}")

def check_signals(symbol="NIFTY"):
    print(f"\n--- 3. Checking Signal Status for {symbol} ---")
    try:
        resp = requests.get(f"{BASE_URL}/signal-analysis/{symbol}", timeout=10)
        data = resp.json()
        
        if data.get('status') == 'OK':
            print(f"✅ Signal Analysis OK for {symbol}")
            print(f"   Current Price: {data.get('current_price')}")
            print(f"   Action: {data.get('verdict', {}).get('action')}")
            print(f"   Confidence: {data.get('verdict', {}).get('confidence')}")
            
            conds = data.get('conditions', {})
            print("   Conditions:")
            for k, v in conds.items():
                status = v.get('status', 'NxN')
                print(f"     - {k}: {status}")
                
            if data.get('current_price') == 0:
                print("❌ CRITICAL: Current Price is 0. WebSocket data not reaching Strategy.")
        else:
            print(f"❌ Signal Analysis Failed: {data.get('error')}")
            
    except Exception as e:
        print(f"❌ Error checking signals: {e}")

def monitor_loop(duration_sec=30):
    print(f"\n--- 4. Monitoring WebSocket for {duration_sec} seconds ---")
    start = time.time()
    while time.time() - start < duration_sec:
        ws_status = check_health()
        if not ws_status:
            print("⚠️ WebSocket is DISCONNECTED. Attempting to force start...")
            try:
                requests.post(f"{BASE_URL}/force-ws-start")
            except:
                pass
        
        time.sleep(5)

if __name__ == "__main__":
    print(f"DEBUG STARTED AT {datetime.now()}")
    
    # 1. Telegram
    check_telegram()
    
    # 2. Monitor Loop
    monitor_loop(20)
    
    # 3. Final Signal Check
    check_signals("NIFTY")
    check_signals("BANKNIFTY")
    
    print("\nDEBUG COMPLETE")
