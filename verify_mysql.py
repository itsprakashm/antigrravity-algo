"""
MySQL Database Verification Script
===================================

Verifies that MySQL database is set up correctly and ready to use.
"""

import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from mysql_service import get_mysql_service
from config import MYSQL_CONFIG
from datetime import datetime, date

def test_connection():
    """Test MySQL connection"""
    print("="*60)
    print("MySQL Database Verification")
    print("="*60)
    print()
    
    print("1. Testing MySQL connection...")
    mysql_db = get_mysql_service(MYSQL_CONFIG)
    
    if not mysql_db:
        print("❌ Failed to connect to MySQL")
        print("\nTroubleshooting:")
        print("- Make sure XAMPP MySQL is running")
        print("- Check database 'algo_trading' exists")
        print("- Verify credentials in config.py")
        return False
    
    print("✅ MySQL connection successful")
    return mysql_db


def test_tables(mysql_db):
    """Test that tables exist"""
    print("\n2. Checking tables...")
    
    query = "SHOW TABLES"
    tables = mysql_db.execute_query(query, fetch=True)
    
    if not tables:
        print("❌ No tables found")
        return False
    
    print(f"✅ Found {len(tables)} tables:")
    for table in tables[:10]:  # Show first 10
        table_name = list(table.values())[0]
        print(f"   - {table_name}")
    
    if len(tables) > 10:
        print(f"   ... and {len(tables) - 10} more")
    
    return True


def test_insert(mysql_db):
    """Test inserting data"""
    print("\n3. Testing data insertion...")
    
    try:
        # Test market price insert
        result = mysql_db.store_market_price({
            'timestamp': datetime.now(),
            'symbol': 'NIFTY',
            'instrument_type': 'FUTURES',
            'token': '99999',
            'trading_symbol': 'TEST',
            'ltp': 24000.00,
            'volume': 1000,
            'exchange': 'NFO'
        })
        
        if result:
            print("✅ Successfully inserted test data")
            
            # Clean up test data
            mysql_db.execute_query("DELETE FROM market_prices WHERE token = '99999'")
            print("✅ Test data cleaned up")
            return True
        else:
            print("❌ Failed to insert test data")
            return False
            
    except Exception as e:
        print(f"❌ Insert test failed: {e}")
        return False


def test_query(mysql_db):
    """Test querying data"""
    print("\n4. Testing data queries...")
    
    try:
        # Test daily trades query
        trades = mysql_db.get_daily_trades(date.today())
        print(f"✅ Query successful - Found {len(trades)} trades for today")
        
        # Test trade analysis
        analysis = mysql_db.get_trade_analysis(date.today())
        print(f"✅ Analysis query successful")
        
        return True
        
    except Exception as e:
        print(f"❌ Query test failed: {e}")
        return False


def show_summary(mysql_db):
    """Show database summary"""
    print("\n" + "="*60)
    print("Database Summary")
    print("="*60)
    
    tables_info = [
        ('market_prices', 'Real-time price ticks'),
        ('candles_5m', '5-minute candles'),
        ('indicators', 'Technical indicators'),
        ('trading_signals', 'Signal generation events'),
        ('trades_detailed', 'Complete trade records'),
        ('pcr_data', 'Put-Call Ratio'),
        ('vix_data', 'Volatility Index'),
        ('option_greeks', 'Option Greeks'),
        ('daily_performance', 'Daily summary'),
        ('missed_opportunities', 'Missed trades')
    ]
    
    print("\nKey Tables:")
    for table, description in tables_info:
        try:
            result = mysql_db.execute_query(
                f"SELECT COUNT(*) as count FROM {table}",
                fetch=True
            )
            count = result[0]['count'] if result else 0
            print(f"  {table:25} - {count:6} records - {description}")
        except:
            print(f"  {table:25} - N/A    - {description}")
    
    print("\n" + "="*60)


def main():
    """Main verification function"""
    
    # Test connection
    mysql_db = test_connection()
    if not mysql_db:
        return
    
    # Test tables
    if not test_tables(mysql_db):
        return
    
    # Test insert
    if not test_insert(mysql_db):
        return
    
    # Test query
    if not test_query(mysql_db):
        return
    
    # Show summary
    show_summary(mysql_db)
    
    print("\n🎉 All tests passed!")
    print("\nYour MySQL database is ready to use!")
    print("\nNext steps:")
    print("1. Start the backend: python backend/app.py")
    print("2. Data will be automatically stored in MySQL")
    print("3. View data in phpMyAdmin: http://localhost/phpmyadmin")
    print("4. Run analytics queries as needed")
    print()


if __name__ == "__main__":
    main()
