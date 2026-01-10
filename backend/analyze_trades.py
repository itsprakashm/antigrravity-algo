import sqlite3
import json

conn = sqlite3.connect('instance/prod_trading.db')
cursor = conn.cursor()

# Get column names first
cursor.execute('PRAGMA table_info(trades)')
all_columns = [col[1] for col in cursor.fetchall()]

print("Available columns:", all_columns)
print()

# Get trades from 2026-01-09
cursor.execute("SELECT * FROM trades WHERE date = '2026-01-09' ORDER BY timestamp")

rows = cursor.fetchall()

print("=" * 150)
print("TRADES FROM 2026-01-09 - BUY/SELL ANALYSIS")
print("=" * 150)

for row in rows:
    trade = dict(zip(all_columns, row))
    
    # Analyze the option type from trading symbol
    symbol_str = trade.get('trading_symbol', '') or ''
    is_ce = 'CE' in symbol_str
    is_pe = 'PE' in symbol_str
    opt_type = 'CE' if is_ce else 'PE' if is_pe else 'UNKNOWN'
    
    print(f"\nTrade ID: {trade.get('id')}")
    print(f"Symbol: {trade.get('symbol')}")
    print(f"Trading Symbol: {trade.get('trading_symbol')}")
    print(f"Option Type: {opt_type}")
    print(f"Side (stored): {trade.get('side')}")
    print(f"Entry Price: ₹{trade.get('entry_price')}")
    print(f"Exit Price: ₹{trade.get('exit_price')}")
    print(f"P&L: ₹{trade.get('pnl')}")
    print(f"Entry Reason: {trade.get('entry_reason')}")
    print(f"Exit Reason: {trade.get('exit_reason')}")
    print(f"Timestamp: {trade.get('timestamp')}")
    print(f"Status: {trade.get('status')}")
    
    # Analysis
    print("\n--- ANALYSIS ---")
    side = trade.get('side', '')
    
    if side == 'SELL' and opt_type == 'CE':
        print("⚠️ ISSUE DETECTED!")
        print("   Side is SELL but option is CE (Call)")
        print("   This means: Market was going UP (bullish)")
        print("   Expected behavior: BUY CE option")
        print("   Actual behavior: System marked it as SELL (wrong!)")
        print("   Root cause: Signal was 'BUY' but got confused with order execution")
    elif side == 'BUY' and opt_type == 'PE':
        print("⚠️ ISSUE DETECTED!")
        print("   Side is BUY but option is PE (Put)")
        print("   This means: Market was going DOWN (bearish)")
        print("   Expected behavior: BUY PE option")
        print("   Actual behavior: System marked it as BUY (correct execution, wrong signal)")
        print("   Root cause: Signal was 'SELL' but we always BUY options")
    elif side == 'SELL' and opt_type == 'PE':
        print("⚠️ ISSUE DETECTED!")
        print("   Side is SELL but option is PE (Put)")
        print("   This means: Market was going DOWN (bearish)")
        print("   Expected behavior: BUY PE option (we buy puts when bearish)")
        print("   Actual behavior: System marked it as SELL")
        print("   Root cause: Signal 'SELL' got stored as trade.side")
    elif side == 'BUY' and opt_type == 'CE':
        print("✅ This looks correct")
        print("   Market was bullish, bought CE option")
    else:
        print(f"Unknown combination: side={side}, opt_type={opt_type}")
    
    print("-" * 100)

print(f"\nTotal trades: {len(rows)}")
print("=" * 150)

conn.close()
