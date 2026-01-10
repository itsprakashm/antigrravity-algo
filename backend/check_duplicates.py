import sqlite3
from datetime import datetime, timedelta

conn = sqlite3.connect('instance/prod_trading.db')
cursor = conn.cursor()

# Check for duplicate open trades on the same day
cursor.execute("""
    SELECT date, symbol, COUNT(*) as count
    FROM trades
    WHERE status = 'OPEN'
    GROUP BY date, symbol
    HAVING count > 1
    ORDER BY date DESC
""")

duplicates = cursor.fetchall()

if duplicates:
    print("⚠️ FOUND DUPLICATE OPEN TRADES:")
    print("Date | Symbol | Count")
    print("-" * 40)
    for row in duplicates:
        print(f"{row[0]} | {row[1]} | {row[2]}")
    print()
else:
    print("✅ No duplicate open trades found")
    print()

# Check recent trades to see if multiple orders were placed
yesterday = (datetime.now() - timedelta(days=1)).date()
cursor.execute("""
    SELECT id, date, symbol, trading_symbol, side, strategy_direction, status, timestamp, entry_reason
    FROM trades
    WHERE date >= ?
    ORDER BY timestamp DESC
    LIMIT 20
""", (yesterday,))

print("Recent trades (last 20):")
print("ID | Date | Symbol | Trading Symbol | Side | Strategy | Status | Time | Reason")
print("-" * 120)

for row in cursor.fetchall():
    print(f"{row[0]} | {row[1]} | {row[2]} | {row[3]} | {row[4]} | {row[5]} | {row[6]} | {row[7]} | {row[8]}")

conn.close()
