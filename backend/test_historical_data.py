"""
Test Historical Data Fetch
===========================
Tests if Angel One API session is valid by fetching historical candles.
"""

import sys
import os
from datetime import datetime, timedelta
import pytz
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from auth_angel import AngelAuth
from historical_data_service import HistoricalDataService

def test_historical_fetch():
    """Test historical data fetch for NIFTY"""
    print("=" * 60)
    print("HISTORICAL DATA FETCH TEST")
    print("=" * 60)
    
    try:
        # Initialize Angel Auth with credentials from .env
        print("\n1. Initializing Angel Authentication...")
        angel_auth = AngelAuth(
            api_key=os.getenv('ANGEL_API_KEY'),
            client_id=os.getenv('ANGEL_CLIENT_ID'),
            pin=os.getenv('ANGEL_PIN'),
            totp_key=os.getenv('ANGEL_TOTP_KEY')
        )
        print(f"   ✅ Angel Auth initialized")
        print(f"   Username: {angel_auth.user_id}")
        
        # Check if logged in
        is_logged_in = angel_auth.is_logged_in()
        print(f"   Login Status: {'✅ LOGGED IN' if is_logged_in else '❌ NOT LOGGED IN'}")
        
        if not is_logged_in:
            print("\n❌ ERROR: Not logged in to Angel One")
            print("   Please login via dashboard first!")
            return
        
        # Initialize Historical Service
        print("\n2. Initializing Historical Data Service...")
        hist_service = HistoricalDataService(angel_auth)
        print("   ✅ Service initialized")
        
        # Test parameters
        print("\n3. Test Parameters:")
        token = "99926000"  # NIFTY 50 index token
        exchange = "NSE"
        symbol_name = "NIFTY"
        interval = "FIVE_MINUTE"
        
        # Calculate timestamps (IST)
        ist = pytz.timezone('Asia/Kolkata')
        to_date = datetime.now(ist)
        from_date = to_date - timedelta(days=2)
        
        print(f"   Symbol: {symbol_name}")
        print(f"   Token: {token}")
        print(f"   Exchange: {exchange}")
        print(f"   Interval: {interval}")
        print(f"   From: {from_date.strftime('%Y-%m-%d %H:%M:%S IST')}")
        print(f"   To: {to_date.strftime('%Y-%m-%d %H:%M:%S IST')}")
        
        # Fetch data
        print("\n4. Fetching Historical Data...")
        print("   (This will show if session is valid...)")
        
        candles = hist_service.get_candles(
            token=token,
            exchange=exchange,
            interval=interval,
            from_date=from_date,
            to_date=to_date
        )
        
        # Analyze response
        print("\n5. Response Analysis:")
        print("   " + "=" * 56)
        
        if candles is None:
            print("   ❌ FAILED: No data returned (likely session expired)")
            print("   Action Required: Login via dashboard")
            return
        
        if isinstance(candles, list) and len(candles) > 0:
            print(f"   ✅ SUCCESS: Received {len(candles)} candles")
            print("\n   Latest 5 Candles:")
            print("   " + "-" * 56)
            print("   Timestamp           | Open    | High    | Low     | Close   | Vol")
            print("   " + "-" * 56)
            
            for candle in candles[-5:]:
                ts = candle[0]
                o, h, l, c, v = candle[1], candle[2], candle[3], candle[4], candle[5]
                print(f"   {ts} | {o:7.2f} | {h:7.2f} | {l:7.2f} | {c:7.2f} | {v}")
            
            print("\n   ✅ ANGEL ONE SESSION IS VALID")
            print("   ✅ Historical data fetch working")
            print("   ✅ System ready for signal generation")
            
        else:
            print(f"   ⚠️  Unexpected response: {candles}")
            print(f"   Type: {type(candles)}")
            
    except Exception as e:
        print("\n❌ ERROR OCCURRED:")
        print("   " + "=" * 56)
        print(f"   {str(e)}")
        print("\n   Full Error Details:")
        import traceback
        traceback.print_exc()
        
        if "Invalid Token" in str(e) or "AG8001" in str(e):
            print("\n   🔴 DIAGNOSIS: Angel One session expired")
            print("   🔧 FIX: Login via dashboard (http://localhost:5000)")
        else:
            print("\n   Check error details above for diagnosis")
    
    print("\n" + "=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)

if __name__ == "__main__":
    test_historical_fetch()
