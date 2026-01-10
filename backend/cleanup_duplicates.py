"""
Cleanup Script: Fix duplicate open trades
Date: 2026-01-10
Purpose: Close duplicate open trades keeping only the first one
"""

import sqlite3
from datetime import datetime

def cleanup_duplicates():
    conn = sqlite3.connect('instance/prod_trading.db')
    cursor = conn.cursor()
    
    try:
        # Find duplicate open trades
        cursor.execute("""
            SELECT date, symbol, COUNT(*) as count
            FROM trades
            WHERE status = 'OPEN'
            GROUP BY date, symbol
            HAVING count > 1
        """)
        
        duplicates = cursor.fetchall()
        
        if not duplicates:
            print("✅ No duplicate open trades found")
            return
        
        print(f"Found {len(duplicates)} sets of duplicate open trades")
        print()
        
        total_closed = 0
        
        for date, symbol, count in duplicates:
            print(f"Processing {symbol} on {date} ({count} open trades)...")
            
            # Get all open trades for this date/symbol, ordered by timestamp
            cursor.execute("""
                SELECT id, timestamp, trading_symbol, entry_price
                FROM trades
                WHERE date = ? AND symbol = ? AND status = 'OPEN'
                ORDER BY timestamp ASC
            """, (date, symbol))
            
            trades = cursor.fetchall()
            
            # Keep the first trade, close the rest
            first_trade_id = trades[0][0]
            print(f"  Keeping trade ID {first_trade_id} (timestamp: {trades[0][1]})")
            
            for trade in trades[1:]:
                trade_id, timestamp, trading_symbol, entry_price = trade
                
                # Close this duplicate trade with reason
                cursor.execute("""
                    UPDATE trades
                    SET status = 'CLOSED',
                        exit_price = ?,
                        exit_reason = 'DUPLICATE_TRADE_CLEANUP',
                        pnl = 0
                    WHERE id = ?
                """, (entry_price, trade_id))
                
                print(f"  Closed duplicate trade ID {trade_id} ({trading_symbol})")
                total_closed += 1
        
        conn.commit()
        print()
        print(f"✅ Cleanup completed! Closed {total_closed} duplicate trades")
        
    except Exception as e:
        conn.rollback()
        print(f"❌ Cleanup failed: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    print("=" * 80)
    print("DUPLICATE TRADES CLEANUP")
    print("=" * 80)
    print()
    
    cleanup_duplicates()
