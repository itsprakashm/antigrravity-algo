"""
Verify database schema - check trades table structure
"""

import sqlite3
from pathlib import Path

db_path = Path(__file__).parent / 'instance' / 'prod_trading.db'

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

print("=" * 60)
print("TRADES TABLE SCHEMA")
print("=" * 60)

cursor.execute("PRAGMA table_info(trades)")
columns = cursor.fetchall()

for col in columns:
    col_id, name, type_, notnull, default, pk = col
    print(f"{col_id:2d}. {name:25s} {type_:10s} {'NOT NULL' if notnull else '':<10s} PK={pk} Default={default}")

conn.close()
