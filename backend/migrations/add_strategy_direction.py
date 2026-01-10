"""
Migration: Add strategy_direction column to trades table
Date: 2026-01-10
Purpose: Separate market direction signal from actual order execution side
"""

import sqlite3
from datetime import datetime

def migrate():
    conn = sqlite3.connect('instance/prod_trading.db')
    cursor = conn.cursor()
    
    try:
        # Check if column already exists
        cursor.execute("PRAGMA table_info(trades)")
        columns = [col[1] for col in cursor.fetchall()]
        
        if 'strategy_direction' in columns:
            print("✅ Column 'strategy_direction' already exists. Skipping migration.")
            return
        
        print("Adding 'strategy_direction' column to trades table...")
        
        # Add the new column
        cursor.execute("""
            ALTER TABLE trades 
            ADD COLUMN strategy_direction TEXT
        """)
        
        # Migrate existing data: 
        # For existing trades, infer strategy_direction from trading_symbol
        # CE options -> BUY signal (bullish)
        # PE options -> SELL signal (bearish)
        cursor.execute("""
            UPDATE trades 
            SET strategy_direction = CASE 
                WHEN trading_symbol LIKE '%CE' THEN 'BUY'
                WHEN trading_symbol LIKE '%PE' THEN 'SELL'
                ELSE side
            END
            WHERE strategy_direction IS NULL
        """)
        
        # Fix the side column for all existing trades to 'BUY' 
        # (since we always BUY options, never SELL/write them)
        cursor.execute("""
            UPDATE trades 
            SET side = 'BUY'
            WHERE side != 'BUY'
        """)
        
        conn.commit()
        print("✅ Migration completed successfully!")
        print("   - Added 'strategy_direction' column")
        print("   - Migrated existing data based on option type (CE/PE)")
        print("   - Fixed 'side' column to 'BUY' for all options trades")
        
        # Show sample of migrated data
        cursor.execute("""
            SELECT id, symbol, trading_symbol, side, strategy_direction, date 
            FROM trades 
            ORDER BY id DESC 
            LIMIT 5
        """)
        
        print("\nSample of migrated trades:")
        print("ID | Symbol | Trading Symbol | Side | Strategy Direction | Date")
        print("-" * 80)
        for row in cursor.fetchall():
            print(f"{row[0]} | {row[1]} | {row[2]} | {row[3]} | {row[4]} | {row[5]}")
        
    except Exception as e:
        conn.rollback()
        print(f"❌ Migration failed: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()
