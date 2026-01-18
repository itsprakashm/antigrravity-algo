"""
Test if MySQL is being stored from WebSocket
"""
import sys
sys.path.insert(0, 'backend')

import requests
import time

print("=" * 60)
print("MySQL WebSocket Storage Test")
print("=" * 60)

# Check WebSocket status
ws_debug = requests.get('http://localhost:5000/ws-debug').json()
print(f"\n1. WebSocket Status:")
print(f"   Connected: {ws_debug.get('connected')}")
print(f"   Prices Count: {ws_debug.get('prices_count')}")
print(f"   Subscribed Tokens: {len(ws_debug.get('subscribed_tokens', []))}")

# Check MySQL directly
from mysql_service import get_mysql_service
from config import MYSQL_CONFIG

db = get_mysql_service(MYSQL_CONFIG)

# Check current count
result = db.execute_query('SELECT COUNT(*) FROM market_prices', fetch=True)
before_count = result[0]['COUNT(*)'] if result else 0
print(f"\n2. MySQL market_prices BEFORE: {before_count} records")

# Wait for 10 seconds to let WebSocket store data
print(f"\n3. Waiting 10 seconds for WebSocket to store data...")
time.sleep(10)

# Check again
result = db.execute_query('SELECT COUNT(*) FROM market_prices', fetch=True)
after_count = result[0]['COUNT(*)'] if result else 0
print(f"\n4. MySQL market_prices AFTER: {after_count} records")

new_records = after_count - before_count
print(f"\n5. New records inserted: {new_records}")

if new_records > 0:
    print("\n✅ SUCCESS: MySQL is storing WebSocket data!")
    # Show recent records
    result = db.execute_query(
        'SELECT timestamp, symbol, ltp FROM market_prices ORDER BY timestamp DESC LIMIT 5',
        fetch=True
    )
    print("\nRecent records:")
    for row in result:
        print(f"  {row['timestamp']} - {row['symbol']}: ₹{row['ltp']}")
else:
    print("\n❌ FAILURE: MySQL is NOT storing WebSocket data!")
    print("\nPossible issues:")
    print("  1. MySQL service not passed to WebSocket service")
    print("  2. Exception in store_market_price method")
    print("  3. WebSocket not calling MySQL storage code")

print("\n" + "=" * 60)
