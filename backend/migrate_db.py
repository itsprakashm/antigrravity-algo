"""
Quick Database Migration Script
Adds entry_time and exit_time columns to trades table
"""

import sqlite3
import os

# Database path (Flask creates in instance folder)
db_path = 'instance/prod_trading.db'

if not os.path.exists(db_path):
    print(f"❌ Database not found: {db_path}")
    print("Checking alternative location...")
    db_path = 'prod_trading.db'
    if not os.path.exists(db_path):
        print(f"❌ Database not found in either location")
        exit(1)

# Connect to database
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

try:
    # Check if columns already exist
    cursor.execute("PRAGMA table_info(trades)")
    columns = [col[1] for col in cursor.fetchall()]
    
    print(f"Current columns: {columns}")
    
    # Add entry_time if not exists
    if 'entry_time' not in columns:
        print("Adding entry_time column...")
        cursor.execute("ALTER TABLE trades ADD COLUMN entry_time DATETIME")
        print("✅ entry_time column added")
    else:
        print("✅ entry_time already exists")
    
    # Add exit_time if not exists
    if 'exit_time' not in columns:
        print("Adding exit_time column...")
        cursor.execute("ALTER TABLE trades ADD COLUMN exit_time DATETIME")
        print("✅ exit_time column added")
    else:
        print("✅ exit_time already exists")
    
    # Commit changes
    conn.commit()
    print("\n✅ Migration completed successfully!")
    
    # Verify
    cursor.execute("PRAGMA table_info(trades)")
    new_columns = [col[1] for col in cursor.fetchall()]
    print(f"\nUpdated columns: {new_columns}")
    
except Exception as e:
    print(f"❌ Migration failed: {e}")
    conn.rollback()
finally:
    conn.close()
