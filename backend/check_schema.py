import sqlite3
from datetime import datetime

conn = sqlite3.connect('instance/prod_trading.db')
cursor = conn.cursor()

# Get column names
cursor.execute('PRAGMA table_info(trades)')
columns = [col[1] for col in cursor.fetchall()]

print("Available columns in trades table:")
print(columns)
print()

# Get all trades to see the structure
cursor.execute("SELECT * FROM trades LIMIT 5")
rows = cursor.fetchall()

print("Sample trades:")
for row in rows:
    print(dict(zip(columns, row)))

conn.close()
