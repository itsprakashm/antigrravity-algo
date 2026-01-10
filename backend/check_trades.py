import sqlite3
from datetime import datetime
import json

conn = sqlite3.connect('instance/prod_trading.db')
cursor = conn.cursor()

# Get column names
cursor.execute('PRAGMA table_info(trades)')
columns = [col[1] for col in cursor.fetchall()]

# Get trades from 2026-01-09
cursor.execute("SELECT * FROM trades WHERE date = '2026-01-09' ORDER BY timestamp")
rows = cursor.fetchall()

print("=" * 200)
print("TRADES FROM 2026-01-09")
print("=" * 200)

for row in rows:
    trade = dict(zip(columns, row))
    print(f"\n{'='*100}")
    print(f"Trade ID: {trade.get('id', 'N/A')}")
    print(f"Symbol: {trade.get('symbol', 'N/A')}")
    print(f"Timestamp: {trade.get('timestamp', 'N/A')}")
    print(f"Side: {trade.get('side', 'N/A')}")
    print(f"Transaction Type: {trade.get('transaction_type', 'N/A')}")
    print(f"Order Type: {trade.get('order_type', 'N/A')}")
    print(f"Entry Price: {trade.get('entry_price', 'N/A')}")
    print(f"Exit Price: {trade.get('exit_price', 'N/A')}")
    print(f"Exit Reason: {trade.get('exit_reason', 'N/A')}")
    print(f"P&L: {trade.get('pnl', 'N/A')}")
    print(f"Quantity: {trade.get('quantity', 'N/A')}")
    print(f"Product Type: {trade.get('product_type', 'N/A')}")
    print(f"Is Paper: {trade.get('is_paper', 'N/A')}")
    
    # Parse signal if available
    if 'signal' in trade and trade['signal']:
        try:
            signal = json.loads(trade['signal'])
            print(f"\nSignal Details:")
            print(f"  - Signal Type: {signal.get('type', 'N/A')}")
            print(f"  - Trend: {signal.get('trend', 'N/A')}")
            print(f"  - Entry Reason: {signal.get('entry_reason', 'N/A')}")
        except:
            print(f"Signal (raw): {trade['signal']}")
    
    print(f"{'='*100}\n")

print(f"\nTotal trades: {len(rows)}")
print("=" * 200)

conn.close()
