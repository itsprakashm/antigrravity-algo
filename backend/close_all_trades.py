"""
Close All Open Trades Script
Safely closes all OPEN trades in the database
"""

import sqlite3
import os
from datetime import datetime

# Database path
db_path = 'instance/prod_trading.db'

if not os.path.exists(db_path):
    print(f"❌ Database not found: {db_path}")
    db_path = 'prod_trading.db'
    if not os.path.exists(db_path):
        print(f"❌ Database not found in either location")
        exit(1)

print(f"Using database: {db_path}")

# Connect to database
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

try:
    # First, check how many open trades exist
    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'OPEN'")
    open_count = cursor.fetchone()[0]
    
    if open_count == 0:
        print("✅ No open trades found. Nothing to close.")
        conn.close()
        exit(0)
    
    # Show open trades
    print(f"\n📊 Found {open_count} OPEN trade(s):")
    print("-" * 80)
    
    cursor.execute("""
        SELECT id, date, symbol, trading_symbol, side, entry_price, quantity, status
        FROM trades 
        WHERE status = 'OPEN'
        ORDER BY id DESC
    """)
    
    open_trades = cursor.fetchall()
    for trade in open_trades:
        trade_id, date, symbol, trading_symbol, side, entry_price, qty, status = trade
        print(f"ID: {trade_id} | {date} | {symbol} | {trading_symbol} | {side} @ ₹{entry_price} x {qty}")
    
    print("-" * 80)
    
    # Confirm before closing
    response = input(f"\n⚠️  Close all {open_count} trade(s)? (yes/no): ")
    
    if response.lower() != 'yes':
        print("❌ Operation cancelled.")
        conn.close()
        exit(0)
    
    # Close all open trades
    exit_time = datetime.now()
    exit_reason = "MANUAL_CLOSE: Cleanup via script"
    
    cursor.execute("""
        UPDATE trades 
        SET status = 'CLOSED',
            exit_time = ?,
            exit_reason = ?,
            exit_price = CASE 
                WHEN exit_price IS NULL THEN entry_price 
                ELSE exit_price 
            END,
            pnl = CASE 
                WHEN pnl IS NULL THEN 0 
                ELSE pnl 
            END
        WHERE status = 'OPEN'
    """, (exit_time, exit_reason))
    
    # Commit changes
    conn.commit()
    
    rows_affected = cursor.rowcount
    print(f"\n✅ Successfully closed {rows_affected} trade(s)")
    print(f"   Exit Time: {exit_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"   Exit Reason: {exit_reason}")
    
    # Verify
    cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'OPEN'")
    remaining = cursor.fetchone()[0]
    
    if remaining == 0:
        print(f"\n✅ Verification: No open trades remaining")
    else:
        print(f"\n⚠️  Warning: {remaining} trades still OPEN")
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    conn.rollback()
finally:
    conn.close()
    print("\n✅ Database connection closed")
