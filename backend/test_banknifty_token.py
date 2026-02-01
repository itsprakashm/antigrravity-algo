"""
Test BANKNIFTY Token (99926009)
================================
Testing the exact token your live system is using
"""

import os
from datetime import datetime, timedelta
import pytz
from dotenv import load_dotenv

load_dotenv()

from auth_angel import AngelAuth

print("="*70)
print("TESTING BANKNIFTY TOKEN 99926009 (Same as Live System)")
print("="*70)

angel_auth = AngelAuth(
    api_key=os.getenv('ANGEL_API_KEY'),
    client_id=os.getenv('ANGEL_CLIENT_ID'),
    pin=os.getenv('ANGEL_PIN'),
    totp_key=os.getenv('ANGEL_TOTP_KEY')
)

success, msg = angel_auth.login()
print(f"\nLogin: {msg}")

smart_api = angel_auth.get_instance()

ist = pytz.timezone('Asia/Kolkata')
to_date = datetime.now(ist)

# Test both intervals
tests = [
    {
        'name': '5-MIN (same as your log)',
        'token': '99926009',
        'interval': 'FIVE_MINUTE',
        'from_date': to_date - timedelta(days=2)
    },
    {
        'name': '15-MIN (same as your log)',
        'token': '99926009',
        'interval': 'FIFTEEN_MINUTE',
        'from_date': to_date - timedelta(days=5)
    },
    {
        'name': 'NIFTY 5-MIN (for comparison)',
        'token': '99926000',
        'interval': 'FIVE_MINUTE',
        'from_date': to_date - timedelta(days=2)
    }
]

for test in tests:
    print(f"\n{'='*70}")
    print(f"TEST: {test['name']}")
    print(f"{'='*70}")
    
    params = {
        "exchange": "NSE",
        "symboltoken": test['token'],
        "interval": test['interval'],
        "fromdate": test['from_date'].strftime("%Y-%m-%d %H:%M"),
        "todate": to_date.strftime("%Y-%m-%d %H:%M")
    }
    
    print(f"Token: {test['token']}")
    print(f"Interval: {test['interval']}")
    print(f"From: {params['fromdate']}")
    print(f"To: {params['todate']}")
    
    try:
        response = smart_api.getCandleData(params)
        
        status = response.get('status')
        message = response.get('message')
        data = response.get('data', [])
        
        print(f"\nAPI Response:")
        print(f"  Status: {status}")
        print(f"  Message: {message}")
        print(f"  Data Count: {len(data) if isinstance(data, list) else 'N/A'}")
        
        if isinstance(data, list) and len(data) > 0:
            print(f"  RESULT: SUCCESS - Got {len(data)} candles")
            print(f"  First: {data[0]}")
            print(f"  Last: {data[-1]}")
        else:
            print(f"  RESULT: EMPTY DATA []")
            print(f"\n  *** THIS IS YOUR ISSUE ***")
            print(f"  Token {test['token']} returns no data!")
            
    except Exception as e:
        print(f"  ERROR: {e}")

print(f"\n{'='*70}")
print("DIAGNOSIS:")
print(f"{'='*70}")
print("If BANKNIFTY (99926009) returns empty but NIFTY works:")
print("  - Issue is the specific token/symbol")
print("  - BANKNIFTY data might not be available for this date range")
print("  - Or wrong exchange (should it be NSE_INDEX?)")
print("="*70)
