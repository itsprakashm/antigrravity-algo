import sys
sys.path.insert(0, 'backend')

from mysql_service import get_mysql_service
from config import MYSQL_CONFIG

try:
    db = get_mysql_service(MYSQL_CONFIG)
    
    # Check market_prices
    result = db.execute_query('SELECT COUNT(*) FROM market_prices', fetch=True)
    market_prices_count = result[0]['COUNT(*)'] if result else 0
    print(f"market_prices: {market_prices_count} records")
    
    # Check pcr_data
    result = db.execute_query('SELECT COUNT(*) FROM pcr_data', fetch=True)
    pcr_count = result[0]['COUNT(*)'] if result else 0
    print(f"pcr_data: {pcr_count} records")
    
    # Check vix_data
    result = db.execute_query('SELECT COUNT(*) FROM vix_data', fetch=True)
    vix_count = result[0]['COUNT(*)'] if result else 0
    print(f"vix_data: {vix_count} records")
    
    # Check recent market_prices
    if market_prices_count > 0:
        result = db.execute_query(
            'SELECT timestamp, symbol, ltp FROM market_prices ORDER BY timestamp DESC LIMIT 5',
            fetch=True
        )
        print("\nRecent market prices:")
        for row in result:
            print(f"  {row['timestamp']} - {row['symbol']}: {row['ltp']}")
    
    print("\nMySQL check complete!")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
