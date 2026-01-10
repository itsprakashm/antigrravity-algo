import sqlite3

conn = sqlite3.connect('instance/prod_trading.db')
cursor = conn.cursor()

cursor.execute("SELECT id, symbol, trading_symbol, side, entry_price, exit_price, pnl, entry_reason FROM trades WHERE date = '2026-01-09' ORDER BY timestamp")
rows = cursor.fetchall()

for row in rows:
    trade_id, symbol, trading_symbol, side, entry, exit, pnl, reason = row
    opt_type = 'CE' if 'CE' in (trading_symbol or '') else 'PE' if 'PE' in (trading_symbol or '') else '?'
    
    print(f"ID:{trade_id} | {symbol} | {trading_symbol} | Type:{opt_type} | Side:{side} | Entry:{entry} | Exit:{exit} | PnL:{pnl}")
    print(f"  Reason: {reason}")
    
    # Check for issue
    if side == 'SELL' and opt_type == 'CE':
        print("  ⚠️ WRONG: SELL + CE (should be BUY signal buying CE)")
    elif side == 'SELL' and opt_type == 'PE':
        print("  ⚠️ WRONG: SELL + PE (bearish signal should BUY PE, not SELL)")
    elif side == 'BUY' and opt_type == 'CE':
        print("  ✅ CORRECT: BUY + CE (bullish)")
    elif side == 'BUY' and opt_type == 'PE':
        print("  ⚠️ WRONG: BUY + PE (this is correct execution but signal was SELL)")
    print()

conn.close()
