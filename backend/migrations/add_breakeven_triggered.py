"""
Migration script to add breakeven_triggered column to trades table
Run this script to update your database schema
"""

import sqlite3
import os
from pathlib import Path

def migrate_db(db_path):
    """Migrate a single database file"""
    if not db_path.exists():
        print(f"  ✗ Database not found at {db_path}")
        return False
    
    print(f"\n  Migrating: {db_path}")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Check if column already exists
        cursor.execute("PRAGMA table_info(trades)")
        columns = [col[1] for col in cursor.fetchall()]
        
        if 'breakeven_triggered' in columns:
            print("    ✓ Column 'breakeven_triggered' already exists. Skipped.")
            return True
        
        # Add the column
        print("    → Adding 'breakeven_triggered' column...")
        cursor.execute("""
            ALTER TABLE trades 
            ADD COLUMN breakeven_triggered BOOLEAN DEFAULT 0
        """)
        
        conn.commit()
        print("    ✓ Migration completed successfully!")
        return True
        
    except sqlite3.Error as e:
        print(f"    ✗ Migration failed: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def migrate():
    """Find and migrate all database files"""
    base_path = Path(__file__).parent.parent
    
    # Possible database locations
    db_paths = [
        base_path / 'instance' / 'prod_trading.db',
        base_path / 'backend' / 'instance' / 'prod_trading.db',
    ]
    
    print("=" * 70)
    print("DATABASE MIGRATION: Adding breakeven_triggered column")
    print("=" * 70)
    
    migrated = 0
    for db_path in db_paths:
        if db_path.exists():
            if migrate_db(db_path):
                migrated += 1
    
    print("\n" + "=" * 70)
    if migrated > 0:
        print(f"✓ Successfully migrated {migrated} database(s)")
    else:
        print("✗ No databases were migrated")
    print("=" * 70)

if __name__ == "__main__":
    migrate()

