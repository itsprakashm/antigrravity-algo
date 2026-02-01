
import sys
import os
import logging
from datetime import datetime

# Setup path
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("PCR_DEBUG")

from auth_angel import AngelAuth
from pcr_service import PCRService
from config import Config

def debug_pcr():
    print("="*50)
    print("🚀 STARTED PCR DEBUGGER")
    print("="*50)

    # 1. Initialize Auth
    print("🔑 Authenticating with Angel One...")
    auth = AngelAuth(
        api_key=Config.ANGEL_API_KEY,
        client_id=Config.ANGEL_CLIENT_ID,
        pin=Config.ANGEL_PIN,
        totp_key=Config.ANGEL_TOTP_KEY
    )
    
    success, msg = auth.login()
    if not success:
        print(f"❌ Login Failed: {msg}")
        return

    print("✅ Login Successful")

    # 2. Init PCR Service
    pcr_service = PCRService(auth)

    # 3. Test NIFTY
    print("\n🔍 Fetching NIFTY PCR...")
    try:
        # Get list first
        full_list = pcr_service._fetch_all_pcr_data()
        if not full_list:
            print("❌ _fetch_all_pcr_data returned None or empty list.")
        else:
            print(f"✅ Received {len(full_list)} items from API")
            print("Top 5 items raw data:")
            for i, item in enumerate(full_list[:5]):
                print(f"  {i+1}. {item}")
            
            # Check specifically for NIFTY matches
            target = "NIFTY"
            matches = [x for x in full_list if x.get('tradingSymbol', '').startswith(target)]
            print(f"\nScanning for '{target}' matches (Top 10):")
            for m in matches[:10]:
                print(f"  - {m.get('tradingSymbol')} : PCR={m.get('pcr')}")

        # Call the main method
        result = pcr_service.get_pcr("NIFTY")
        print("\n👉 Result for NIFTY:")
        print(result)

    except Exception as e:
        print(f"❌ Exception: {e}")

if __name__ == "__main__":
    debug_pcr()
