"""
Direct MySQL Storage Test
"""
import sys
sys.path.insert(0, 'backend')

from mysql_service import get_mysql_service
from config import MYSQL_CONFIG
from datetime import datetime

print("Testing direct MySQL storage...")

db = get_mysql_service(MYSQL_CONFIG)

# Try to store a test price
test_data = {
    'timestamp': datetime.now(),
    'symbol': 'NIFTY',
    'instrument_type': 'FUTURES',
    'token': '49229',
    'trading_symbol': 'NIFTY_FUT',
    'ltp': 25786.50,
    'volume': 1000,
    'oi': 5000,
    'exchange': 'NFO'
}

print(f"\nAttempting to store test data: {test_data['symbol']} = ₹{test_data['ltp']}")

try:
    result = db.store_market_price(test_data)
    print(f"✅ Storage result: {result}")
    
    # Verify it was stored
    check = db.execute_query('SELECT COUNT(*) FROM market_prices', fetch=True)
    count = check[0]['COUNT(*)'] if check else 0
    print(f"✅ Total records in market_prices: {count}")
    
    if count > 0:
        # Show the record
        recent = db.execute_query(
            'SELECT timestamp, symbol, ltp FROM market_prices ORDER BY timestamp DESC LIMIT 1',
            fetch=True
        )
        if recent:
            print(f"✅ Most recent record: {recent[0]['symbol']} = ₹{recent[0]['ltp']} at {recent[0]['timestamp']}")
    
except Exception as e:
    print(f"❌ ERROR: {e}")
    import traceback
    traceback.print_exc()
