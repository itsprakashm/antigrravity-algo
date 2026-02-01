"""
Test with Request/Response Logging
===================================
Shows exact API request and response
"""

import os
import json
from datetime import datetime, timedelta
import pytz
from dotenv import load_dotenv

load_dotenv()

from auth_angel import AngelAuth

print("="*70)
print("ANGEL ONE API - REQUEST/RESPONSE INSPECTOR")
print("="*70)

# Initialize Angel Auth
print("\n[1] Initializing and logging in...")
angel_auth = AngelAuth(
    api_key=os.getenv('ANGEL_API_KEY'),
    client_id=os.getenv('ANGEL_CLIENT_ID'),
    pin=os.getenv('ANGEL_PIN'),
    totp_key=os.getenv('ANGEL_TOTP_KEY')
)

success, message = angel_auth.login()
print(f"    Login: {message}")

if not success:
    print("\n[ERROR] Cannot proceed without login")
    exit(1)

# Get the SmartAPI instance
smart_api = angel_auth.get_instance()

# Prepare request parameters
print("\n[2] Preparing API Request...")
ist = pytz.timezone('Asia/Kolkata')
to_datetime = datetime.now(ist)
from_datetime = to_datetime - timedelta(days=5)

# Format as Angel One expects
params = {
    "exchange": "NSE",
    "symboltoken": "99926000",  # NIFTY 50
    "interval": "FIVE_MINUTE",
    "fromdate": from_datetime.strftime("%Y-%m-%d %H:%M"),
    "todate": to_datetime.strftime("%Y-%m-%d %H:%M")
}

print("\n[3] REQUEST PARAMETERS:")
print("="*70)
print(json.dumps(params, indent=2))
print("="*70)

# Make the API call
print("\n[4] Calling Angel One Historical API...")
print("    Endpoint: getCandleData")

try:
    response = smart_api.getCandleData(params)
    
    print("\n[5] RAW API RESPONSE:")
    print("="*70)
    print(json.dumps(response, indent=2, default=str))
    print("="*70)
    
    # Analyze response
    print("\n[6] RESPONSE ANALYSIS:")
    print("-"*70)
    print(f"    Status: {response.get('status')}")
    print(f"    Message: {response.get('message')}")
    print(f"    Error Code: {response.get('errorcode', 'None')}")
    
    data = response.get('data', [])
    print(f"    Data Type: {type(data)}")
    print(f"    Data Length: {len(data) if isinstance(data, list) else 'N/A'}")
    
    if isinstance(data, list) and len(data) > 0:
        print(f"\n    First Candle: {data[0]}")
        print(f"    Last Candle: {data[-1]}")
        print(f"\n    ✅ SUCCESS: Received {len(data)} candles")
    elif isinstance(data, list) and len(data) == 0:
        print(f"\n    ⚠️  EMPTY: API returned empty data array")
        print(f"    Reason: No trading data for this date range")
        print(f"    Date Range: {params['fromdate']} to {params['todate']}")
    else:
        print(f"\n    ❌ UNEXPECTED: data is {type(data)}")
        
except Exception as e:
    print("\n[ERROR] Exception during API call:")
    print("="*70)
    print(f"    Error: {str(e)}")
    print("\n    Full Traceback:")
    import traceback
    traceback.print_exc()

print("\n" + "="*70)
print("TEST COMPLETE")
print("="*70)
