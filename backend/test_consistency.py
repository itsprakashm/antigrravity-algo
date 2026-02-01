"""
Consistency Test - Multiple API Calls
======================================
Runs API calls 6 times for both 5min and 15min intervals
"""

import os
import time
from datetime import datetime, timedelta
import pytz
from dotenv import load_dotenv

load_dotenv()

from auth_angel import AngelAuth

print("="*70)
print("ANGEL ONE API - CONSISTENCY TEST (6x for 5min & 15min)")
print("="*70)

# Initialize
angel_auth = AngelAuth(
    api_key=os.getenv('ANGEL_API_KEY'),
    client_id=os.getenv('ANGEL_CLIENT_ID'),
    pin=os.getenv('ANGEL_PIN'),
    totp_key=os.getenv('ANGEL_TOTP_KEY')
)

success, message = angel_auth.login()
print(f"\n[LOGIN] {message}")

if not success:
    exit(1)

smart_api = angel_auth.get_instance()

# Test setup
ist = pytz.timezone('Asia/Kolkata')
to_datetime = datetime.now(ist)
from_datetime = to_datetime - timedelta(days=5)

intervals = ["FIVE_MINUTE", "FIFTEEN_MINUTE"]

for interval in intervals:
    print(f"\n{'='*70}")
    print(f"TESTING: {interval}")
    print(f"{'='*70}")
    
    results = []
    
    for run in range(1, 7):
        print(f"\nRun #{run}:")
        
        params = {
            "exchange": "NSE",
            "symboltoken": "99926000",
            "interval": interval,
            "fromdate": from_datetime.strftime("%Y-%m-%d %H:%M"),
            "todate": to_datetime.strftime("%Y-%m-%d %H:%M")
        }
        
        start_time = time.time()
        
        try:
            response = smart_api.getCandleData(params)
            elapsed = time.time() - start_time
            
            status = response.get('status', False)
            message = response.get('message', 'Unknown')
            data = response.get('data', [])
            data_count = len(data) if isinstance(data, list) else 0
            
            result = {
                'run': run,
                'status': status,
                'message': message,
                'count': data_count,
                'elapsed': elapsed
            }
            results.append(result)
            
            status_icon = "OK" if status and data_count > 0 else "FAIL"
            print(f"  [{status_icon}] Status: {status} | Count: {data_count} | Time: {elapsed:.2f}s")
            
            if data_count == 0:
                print(f"       Response: {response}")
            
        except Exception as e:
            print(f"  [ERROR] {str(e)}")
            results.append({
                'run': run,
                'status': False,
                'message': str(e),
                'count': 0,
                'elapsed': time.time() - start_time
            })
        
        # Small delay to avoid rate limiting
        if run < 6:
            time.sleep(0.5)
    
    # Summary for this interval
    print(f"\n{'-'*70}")
    print(f"{interval} SUMMARY:")
    print(f"{'-'*70}")
    
    success_count = sum(1 for r in results if r['status'] and r['count'] > 0)
    fail_count = len(results) - success_count
    avg_count = sum(r['count'] for r in results) / len(results) if results else 0
    avg_time = sum(r['elapsed'] for r in results) / len(results) if results else 0
    
    print(f"  Total Runs: {len(results)}")
    print(f"  Successful: {success_count}")
    print(f"  Failed: {fail_count}")
    print(f"  Avg Candles: {avg_count:.0f}")
    print(f"  Avg Time: {avg_time:.2f}s")
    
    if fail_count > 0:
        print(f"\n  Failed Runs:")
        for r in results:
            if not r['status'] or r['count'] == 0:
                print(f"    Run #{r['run']}: {r['message']}")

print(f"\n{'='*70}")
print("OVERALL CONCLUSION:")
print(f"{'='*70}")
print("If all runs show success with data:")
print("  - API is reliable and consistent")
print("  - System ready for live trading")
print("\nIf some runs fail or return empty:")
print("  - May indicate rate limiting")
print("  - Or intermittent API issues")
print("  - Check fail patterns")
print("="*70)
