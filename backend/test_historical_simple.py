"""
Simple Historical Data Test
============================
Tests Angel One API historical data fetch with ASCII-only output
"""

import os
from datetime import datetime, timedelta
import pytz
from dotenv import load_dotenv

load_dotenv()

from auth_angel import AngelAuth
from historical_data_service import HistoricalDataService

print("="*60)
print("ANGEL ONE API TEST - Historical Data Fetch")
print("="*60)

try:
    # Initialize
    print("\n[1] Initializing Angel Auth...")
    angel_auth = AngelAuth(
        api_key=os.getenv('ANGEL_API_KEY'),
        client_id=os.getenv('ANGEL_CLIENT_ID'),
        pin=os.getenv('ANGEL_PIN'),
        totp_key=os.getenv('ANGEL_TOTP_KEY')
    )
    print("    Angel Auth created")
    
    # Check login
    is_logged_in = angel_auth.is_logged_in()
    print(f"    Login Status: {'LOGGED IN' if is_logged_in else 'NOT LOGGED IN'}")
    
    if not is_logged_in:
        print("\n[ERROR] Not logged in!")
        print("Action: Please login via dashboard first!")
        exit(1)
    
    # Initialize service
    print("\n[2] Creating Historical Data Service...")
    hist_service = HistoricalDataService(angel_auth)
    print("    Service ready")
    
    # Test parameters
    print("\n[3] Test Parameters:")
    token = "99926000"  # NIFTY 50
    exchange = "NSE"
    interval = "FIVE_MINUTE"
    
    ist = pytz.timezone('Asia/Kolkata')
    to_date = datetime.now(ist)
    from_date = to_date - timedelta(days=5)
    
    print(f"    Symbol: NIFTY")
    print(f"    Token: {token}")
    print(f"    Interval: {interval}")
    print(f"    From: {from_date.strftime('%Y-%m-%d %H:%M')}")
    print(f"    To: {to_date.strftime('%Y-%m-%d %H:%M')}")
    print(f"    Period: Last 5 days")
    
    # Fetch
    print("\n[4] Fetching data from Angel One API...")
    print("    (If this takes long, API might be slow...)")
    
    candles = hist_service.get_candles(
        token=token,
        exchange=exchange,
        interval=interval,
        from_date=from_date,
        to_date=to_date
    )
    
    print(f"    Raw response type: {type(candles)}")
    print(f"    Candles is None: {candles is None}")
    if candles is not None:
        print(f"    Candles length: {len(candles) if isinstance(candles, list) else 'N/A'}")
    
    # Results
    print("\n[5] RESULTS:")
    print("="*60)
    
    if candles is None:
        print("FAILED: No data returned")
        print("Diagnosis: Session likely expired")
        print("Fix: Login via dashboard at http://localhost:5000")
        
    elif isinstance(candles, list) and len(candles) > 0:
        print(f"SUCCESS: Received {len(candles)} candles")
        print("\nLatest 5 Candles:")
        print("-"*60)
        print("Timestamp            | Open   | High   | Low    | Close  ")
        print("-"*60)
        
        for candle in candles[-5:]:
            ts = candle[0]
            o, h, l, c = candle[1], candle[2], candle[3], candle[4]
            print(f"{ts} | {o:6.2f} | {h:6.2f} | {l:6.2f} | {c:6.2f}")
        
        print("\n" + "="*60)
        print("CONCLUSION:")
        print("  [OK] Angel One session is VALID")
        print("  [OK] Historical data fetch WORKING")
        print("  [OK] System ready for live trading")
        print("="*60)
    else:
        print(f"Unexpected response: {type(candles)}")
        
except Exception as e:
    print("\n[ERROR]:")
    print("="*60)
    print(str(e))
    
    if "Invalid Token" in str(e) or "AG8001" in str(e):
        print("\nDiagnosis: Angel One session EXPIRED")
        print("Fix: Login at http://localhost:5000")
    
    print("\nFull traceback:")
    import traceback
    traceback.print_exc()

print("\n" + "="*60)
print("TEST COMPLETE")
print("="*60)
