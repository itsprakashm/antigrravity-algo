"""
Direct 5-Day Historical Data Test
==================================
Simplified test to fetch 5 days of data and show exact API response
"""

import os
from datetime import datetime, timedelta
import pytz
from dotenv import load_dotenv

load_dotenv()

from auth_angel import AngelAuth
from historical_data_service import HistoricalDataService

print("="*70)
print("5-DAY HISTORICAL DATA FETCH TEST")
print("="*70)

# Initialize Angel Auth
print("\n[1] Initializing Angel Auth...")
angel_auth = AngelAuth(
    api_key=os.getenv('ANGEL_API_KEY'),
    client_id=os.getenv('ANGEL_CLIENT_ID'),
    pin=os.getenv('ANGEL_PIN'),
    totp_key=os.getenv('ANGEL_TOTP_KEY')
)

# Try to login/initialize
print("\n[2] Attempting login...")
success, message = angel_auth.login()
print(f"    Login result: {message}")

if not success:
    print("\n[ERROR] Login failed - cannot proceed")
    print("="*70)
    exit(1)

# Create historical service
print("\n[3] Creating Historical Data Service...")
hist_service = HistoricalDataService(angel_auth)

# Test parameters
print("\n[4] Test Parameters:")
token = "99926000"  # NIFTY 50
exchange = "NSE"
interval = "FIVE_MINUTE"

ist = pytz.timezone('Asia/Kolkata')
to_date = datetime.now(ist)
from_date = to_date - timedelta(days=5)

print(f"    Symbol: NIFTY")
print(f"    Token: {token}")
print(f"    Exchange: {exchange}")
print(f"    Interval: {interval}")
print(f"    From: {from_date.strftime('%Y-%m-%d %H:%M IST')}")
print(f"    To: {to_date.strftime('%Y-%m-%d %H:%M IST')}")

# Fetch data
print("\n[5] Fetching historical candles...")
print("    (Calling Angel One API...)")

try:
    candles = hist_service.get_candles(
        token=token,
        exchange=exchange,
        interval=interval,
        from_date=from_date,
        to_date=to_date
    )
    
    print(f"\n[6] API RESPONSE:")
    print("="*70)
    print(f"    Response Type: {type(candles)}")
    print(f"    Is None: {candles is None}")
    
    if candles is None:
        print("\n    RESULT: No data (None returned)")
        print("    REASON: Likely API error or no data for date range")
        
    elif isinstance(candles, list):
        print(f"    List Length: {len(candles)}")
        
        if len(candles) == 0:
            print("\n    RESULT: EMPTY LIST []")
            print("    DIAGNOSIS:")
            print("      - API call successful (no error)")
            print("      - No candle data for requested date range")
            print("      - Possible reasons:")
            print("        1. Market closed on requested dates")
            print("        2. Weekend/holiday - no trading")
            print("        3. Historical data not yet available")
            
        else:
            print(f"\n    SUCCESS: Got {len(candles)} candles")
            print("\n    First 3 Candles:")
            print("    " + "-"*66)
            print("    Timestamp              | Open   | High   | Low    | Close | Vol")
            print("    " + "-"*66)
            for candle in candles[:3]:
                ts, o, h, l, c, v = candle[0], candle[1], candle[2], candle[3], candle[4], candle[5]
                print(f"    {ts} | {o:6.2f} | {h:6.2f} | {l:6.2f} | {c:6.2f} | {v:6d}")
            
            print("\n    Last 3 Candles:")
            print("    " + "-"*66)
            for candle in candles[-3:]:
                ts, o, h, l, c, v = candle[0], candle[1], candle[2], candle[3], candle[4], candle[5]
                print(f"    {ts} | {o:6.2f} | {h:6.2f} | {l:6.2f} | {c:6.2f} | {v:6d}")
                
            print("\n    CONCLUSION:")
            print(f"      [OK] API session VALID")
            print(f"      [OK] Historical data available")
            print(f"      [OK] System ready for trading")
    else:
        print(f"\n    UNEXPECTED: Response is {type(candles)}")
        print(f"    Value: {candles}")
        
except Exception as e:
    print(f"\n[ERROR] Exception occurred:")
    print("="*70)
    print(f"    Error: {str(e)}")
    print(f"\n    Full traceback:")
    import traceback
    traceback.print_exc()
    
    if "Invalid Token" in str(e) or "AG8001" in str(e):
        print("\n    DIAGNOSIS: Session expired")
        print("    FIX: Re-login via dashboard")
    elif "data" in str(e).lower() and "empty" in str(e).lower():
        print("\n    DIAGNOSIS: No data for date range")
        print("    INFO: Market may be closed")
    else:
        print("\n    DIAGNOSIS: Unknown error - check logs")

print("\n" + "="*70)
print("TEST COMPLETE")
print("="*70)
