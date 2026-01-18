"""
Direct SQL approach to check and close stale trades
"""
import sqlite3
from datetime import date

DB_PATH = 'backend/prod_trading.db'

# Connect to database
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

print("=" * 60)
print("CHECKING OPEN TRADES")
print("=" * 60)

# Get all open trades
cursor.execute("""
    SELECT id, symbol, trading_symbol, side, entry_price, quantity, 
           date, timestamp, status
    FROM trade_info
    WHERE status = 'OPEN'
""")

open_trades = cursor.fetchall()

print(f"\nTotal open trades: {len(open_trades)}")

if len(open_trades) == 0:
    print("\n✅ No open trades found")
else:
    today = str(date.today())
    stale_trades = []
    
    print("\nOpen trades details:")
    print("-" * 60)
    
    for trade in open_trades:
        trade_id, symbol, trading_symbol, side, entry_price, qty, trade_date, timestamp, status = trade
        
        is_stale = trade_date and trade_date < today
        
        print(f"\nTrade ID: {trade_id}")
        print(f"  Symbol: {symbol}")
        print(f"  Trading Symbol: {trading_symbol}")
        print(f"  Side: {side}")
        print(f"  Entry Price: ₹{entry_price}")
        print(f"  Quantity: {qty}")
        print(f"  Date: {trade_date}")
        print(f"  Timestamp: {timestamp}")
        print(f"  Status: {'⚠️ STALE (past dated)' if is_stale else '✅ Today'}")
        
        if is_stale:
            stale_trades.append(trade_id)
    
    if stale_trades:
        print("\n" + "=" * 60)
        print(f"Found {len(stale_trades)} STALE trade(s) to close")
        print(f"Trade IDs: {stale_trades}")
        print("=" * 60)
        
        response = input("\nDo you want to close these stale trades? (yes/no): ")
        
        if response.lower() in ['yes', 'y']:
            for trade_id in stale_trades:
                print(f"\nClosing Trade ID {trade_id}...")
                
                # Get entry price for this trade
                cursor.execute("SELECT entry_price FROM trade_info WHERE id = ?", (trade_id,))
                entry_price = cursor.fetchone()[0]
                
                # Close the trade
                cursor.execute("""
                    UPDATE trade_info 
                    SET status = 'CLOSED',
                        exit_price = ?,
                        exit_reason = 'MANUAL_CLOSE_STALE_TRADE',
                        pnl = 0
                    WHERE id = ?
                """, (entry_price, trade_id))
                
                conn.commit()
                print(f"  ✅ Trade ID {trade_id} closed successfully")
            
            print(f"\n✅ Successfully closed {len(stale_trades)} stale trade(s)")
        else:
            print("\n❌ Cancelled - no trades were closed")
    else:
        print("\n✅ All open trades are from today - no stale trades found")

conn.close()
print("\n" + "=" * 60)
