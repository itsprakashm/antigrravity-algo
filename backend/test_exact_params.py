"""
Test EXACT Parameters from Live System Logs
============================================
Replicating the exact request that's failing in production
"""

import os
from datetime import datetime
import pytz
from dotenv import load_dotenv

load_dotenv()

from auth_angel import AngelAuth

print("="*70)
print("TESTING EXACT PARAMETERS FROM YOUR LIVE SYSTEM LOGS")
print("="*70)

angel_auth = AngelAuth(
    api_key=os.getenv('ANGEL_API_KEY'),
    client_id=os.getenv('ANGEL_CLIENT_ID'),
    pin=os.getenv('ANGEL_PIN'),
    totp_key=os.getenv('ANGEL_TOTP_KEY')
)

angel_auth.login()
smart_api = angel_auth.get_instance()

# EXACT parameters from your logs
tests = [
    {
        'name': 'FIVE_MINUTE (from your log)',
        'token': '99926009',
        'interval': 'FIVE_MINUTE',
        'from': '2026-01-30 14:31',  # Exact from your log
        'to': '2026-02-01 14:31'
    },
    {
        'name': 'FIFTEEN_MINUTE (from your log)',
        'token': '99926009',
        'interval': 'FIFTEEN_MINUTE',
        'from': '2026-01-27 14:31',  # Exact from your log
        'to': '2026-02-01 14:31'
    },
    {
        'name': 'Today only (testing)',
        'token': '99926009',
        'interval': 'FIVE_MINUTE',
        'from': '2026-02-01 09:15',  # Just today
        'to': '2026-02-01 14:33'
    },
    {
        'name': 'Last trading day (Jan 31)',
        'token': '99926009',
        'interval': 'FIVE_MINUTE',
        'from': '2026-01-31 09:15',  # Friday
        'to': '2026-01-31 15:30'
    }
]

for test in tests:
    print(f"\n{'='*70}")
    print(f"{test['name']}")
    print(f"{'='*70}")
    
    params = {
        "exchange": "NSE",
        "symboltoken": test['token'],
        "interval": test['interval'],
        "fromdate": test['from'],
        "todate": test['to']
    }
    
    print(f"Request:")
    print(f"  Token: {params['symboltoken']}")
    print(f"  Interval: {params['interval']}")
    print(f"  From: {params['fromdate']}")
    print(f"  To: {params['todate']}")
    
    response = smart_api.getCandleData(params)
    
    status = response.get('status')
    data = response.get('data', [])
    count = len(data) if isinstance(data, list) else 0
    
    print(f"\nResponse:")
    print(f"  Status: {status}")
    print(f"  Message: {response.get('message')}")
    print(f"  Data Count: {count}")
    
    if count > 0:
        print(f"  RESULT: SUCCESS - {count} candles")
        print(f"  First: {data[0]}")
        print(f"  Last: {data[-1]}")
    else:
        print(f"  RESULT: EMPTY []")
        print(f"  *** REPRODUCED THE ISSUE ***")

print(f"\n{'='*70}")
print("CONCLUSION:")
print(f"{'='*70}")
print("If 'from your log' tests return EMPTY:")
print("  - Date range includes non-trading days")
print("  - Jan 30 might be Saturday/Sunday")
print("  - System needs to calculate from last trading day")
print("\nIf 'Today only' or 'Last trading day' have data:")
print("  - API works fine")
print("  - Issue is date range calculation in live_engine.py")
print("="*70)
