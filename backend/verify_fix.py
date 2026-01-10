import sqlite3

conn = sqlite3.connect('instance/prod_trading.db')
cursor = conn.cursor()

cursor.execute("""
    SELECT id, symbol, trading_symbol, side, strategy_direction, 
           entry_price, exit_price, pnl, entry_reason, timestamp
    FROM trades 
    WHERE date = '2026-01-09' 
    ORDER BY timestamp
""")
rows = cursor.fetchall()

print("=" * 120)
print("TRADES FROM 2026-01-09 - AFTER FIX")
print("=" * 120)

for row in rows:
    trade_id, symbol, trading_symbol, side, strategy_dir, entry, exit, pnl, reason, timestamp = row
    opt_type = 'CE' if 'CE' in (trading_symbol or '') else 'PE' if 'PE' in (trading_symbol or '') else '?'
    
    print(f"\nID: {trade_id}")
    print(f"Symbol: {symbol}")
    print(f"Trading Symbol: {trading_symbol}")
    print(f"Option Type: {opt_type}")
    print(f"Order Side (actual): {side}")
    print(f"Strategy Direction (signal): {strategy_dir}")
    print(f"Entry: ₹{entry} | Exit: ₹{exit} | P&L: ₹{pnl}")
    print(f"Timestamp: {timestamp}")
    print(f"Reason: {reason}")
    
    # Verify correctness
    print("\n--- VERIFICATION ---")
    
    # Check 1: Order side should always be BUY for options
    if side == 'BUY':
        print("✅ Order Side: Correct (BUY - we buy options)")
    else:
        print(f"❌ Order Side: Wrong (should be BUY, got {side})")
    
    # Check 2: Strategy direction should match option type
    if strategy_dir == 'BUY' and opt_type == 'CE':
        print("✅ Strategy: Correct (BUY signal → CE option for bullish)")
    elif strategy_dir == 'SELL' and opt_type == 'PE':
        print("✅ Strategy: Correct (SELL signal → PE option for bearish)")
    elif strategy_dir == 'BUY' and opt_type == 'PE':
        print(f"❌ Strategy: Wrong (BUY signal should use CE, not PE)")
    elif strategy_dir == 'SELL' and opt_type == 'CE':
        print(f"❌ Strategy: Wrong (SELL signal should use PE, not CE)")
    else:
        print(f"⚠️ Strategy: Unknown combination (signal={strategy_dir}, type={opt_type})")
    
    print("-" * 100)

print(f"\nTotal trades: {len(rows)}")
print("=" * 120)

conn.close()
