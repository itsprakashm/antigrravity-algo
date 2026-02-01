"""
Test Historical Data with Different Date Ranges
================================================
Since API session is valid, test different date ranges to get data
"""

import os
from datetime import datetime, timedelta
import pytz
from dotenv import load_dotenv

load_dotenv()

from auth_angel import AngelAuth
from historical_data_service import HistoricalDataService

print("="*70)
print("TESTING DIFFERENT DATE RANGES FOR HISTORICAL DATA")
print("="*70)

# Initialize
angel_auth = AngelAuth(
    api_key=os.getenv('ANGEL_API_KEY'),
    client_id=os.getenv('ANGEL_CLIENT_ID'),
    pin=os.getenv('ANGEL_PIN'),
    totp_key=os.getenv('ANGEL_TOTP_KEY')
)

hist_service = HistoricalDataService(angel_auth)
token = "99926000"  # NIFTY 50
exchange = "NSE"
ist = pytz.timezone('Asia/Kolkata')

# Test different date ranges
test_cases = [
    {
        'name': 'Last Week (Jan 27-31)',
        'from_date': datetime(2026, 1, 27, 9, 30, tzinfo=ist),
        'to_date': datetime(2026, 1, 31, 15, 30, tzinfo=ist),
        'interval': 'FIFTEEN_MINUTE'
    },
    {
        'name': 'Last Trading Day (Jan 31)',
        'from_date': datetime(2026, 1, 31, 9, 15, tzinfo=ist),
        'to_date': datetime(2026, 1, 31, 15, 30, tzinfo=ist),
        'interval': 'FIVE_MINUTE'
    },
    {
        'name': 'Today so far (Feb 1)',
        'from_date': datetime(2026, 2, 1, 9, 15, tzinfo=ist),
        'to_date': datetime.now(ist),
        'interval': 'FIVE_MINUTE'
    },
]

for i, test in enumerate(test_cases, 1):
    print(f"\n[{i}] Testing: {test['name']}")
    print(f"    Range: {test['from_date'].strftime('%Y-%m-%d %H:%M')} to {test['to_date'].strftime('%Y-%m-%d %H:%M')}")
    print(f"    Interval: {test['interval']}")
    
    try:
        candles = hist_service.get_candles(
            token=token,
            exchange=exchange,
            interval=test['interval'],
            from_date=test['from_date'],
            to_date=test['to_date']
        )
        
        if candles and len(candles) > 0:
            print(f"    SUCCESS: Got {len(candles)} candles")
            print(f"    First candle: {candles[0][0]} | Close: {candles[0][4]}")
            print(f"    Last candle:  {candles[-1][0]} | Close: {candles[-1][4]}")
        else:
            print(f"    EMPTY: No data for this range")
            
    except Exception as e:
        print(f"    ERROR: {str(e)}")

print("\n" + "="*70)
print("CONCLUSION:")
print("="*70)

# Try one more time with a guaranteed trading day
print("\nFinal test with Jan 30 (Thursday - definitely a trading day):")
thursday = datetime(2026, 1, 30, 9, 15, tzinfo=ist)
thursday_end = datetime(2026, 1, 30, 15, 30, tzinfo=ist)

candles = hist_service.get_candles(
    token=token,
    exchange=exchange,
    interval='ONE_HOUR',
    from_date=thursday,
    to_date=thursday_end
)

if candles and len(candles) > 0:
    print(f"SUCCESS: Got {len(candles)} hourly candles for Jan 30")
    print("\nIF THIS WORKS:")
    print("  - Your API session is VALID")
    print("  - Historical data fetch WORKS")
    print("  - Problem: No data for Feb 1 (market likely closed)")
    print("\nSOLUTION:")
    print("  - System will work when market opens on Monday Feb 3")
    print("  - WebSocket prices may show cached/last traded prices")
else:
    print("STILL EMPTY - Contact support or check Angel One status")

print("="*70)
