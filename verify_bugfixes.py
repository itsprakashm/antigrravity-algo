"""
Trade State Bug Fix Verification Script
Checks if all required fixes are in place
Run this to validate the implementation
"""

import os
import re

def check_file_content(filepath, checks):
    """Check if file contains required patterns"""
    if not os.path.exists(filepath):
        return f"❌ File not found: {filepath}"
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    results = []
    for check_name, pattern in checks.items():
        if re.search(pattern, content, re.MULTILINE | re.DOTALL):
            results.append(f"  ✅ {check_name}")
        else:
            results.append(f"  ❌ {check_name}")
    
    return "\n".join(results)

def main():
    print("=" * 60)
    print("TRADE STATE BUG FIX VERIFICATION")
    print("=" * 60)
    print()
    
    # Check 1: strategy_engine.py
    print("📄 Checking: backend/strategy_engine.py")
    print("-" * 60)
    strategy_checks = {
        "Exit Priority - TSL First": r"# 1.?.? TRAILING STOP LOSS.*HIGHEST PRIORITY",
        "Exit Priority - SL Second": r"# 2.?.? HARD STOP LOSS",
        "Exit Priority - Target Third": r"# 3.?.? TARGET",
        "Exit Priority - Time Last": r"# 4.?.? TIME EXIT.*LAST",
        "Separate TSL Reason": r"'TRAILING_STOPLOSS'",
        "Separate SL Reason": r"'STOPLOSS'",
        "Reversal Exit Method": r"def check_reversal_exit.*df_5m.*df_15m.*trade_side",
        "Reversal Logic BUY": r"if st_5m_dir == -1 and st_15m_dir == -1.*REVERSAL DETECTED",
        "Reversal Logic SELL": r"if st_5m_dir == 1 and st_15m_dir == 1.*REVERSAL DETECTED"
    }
    print(check_file_content("backend/strategy_engine.py", strategy_checks))
    print()
    
    # Check 2: live_engine.py - Entry
    print("📄 Checking: backend/live_engine.py (Entry)")
    print("-" * 60)
    entry_checks = {
        "Target Calculation": r"trade\.target = entry_price \+ \(2 \* risk\)",
        "Trailing SL Initialization": r"trade\.trailing_sl = trade\.stop_loss",
        "Telegram - Entry Field": r"Entry:.*entry_price",
        "Telegram - Target Field": r"Target:.*trade\.target",
        "Telegram - Stop Loss Field": r"Stop Loss:.*trade\.stop_loss",
        "Telegram - Trailing SL Field": r"Trailing SL:.*trade\.trailing_sl"
    }
    print(check_file_content("backend/live_engine.py", entry_checks))
    print()
    
    # Check 3: live_engine.py - Exit
    print("📄 Checking: backend/live_engine.py (Exit)")
    print("-" * 60)
    exit_checks = {
        "Reversal Exit Integration": r"check_reversal_exit.*df_5m.*df_15m.*trade\.side",
        "Reversal Exit Reason": r"reason = 'REVERSAL_EXIT'",
        "Exit P&L Fetch": r"closed_trade = TradeInfo\.query\.get\(trade\.id\)",
        "Telegram - Exit P&L": r"P&L:.*pnl.*\+\.2f",
        "Telegram - Exit Reason": r"Exit Reason:.*reason",
        "One Trade Check": r"if not current_trade:.*handle_signal_check"
    }
    print(check_file_content("backend/live_engine.py", exit_checks))
    print()
    
    # Summary
    print("=" * 60)
    print("VERIFICATION COMPLETE")
    print("=" * 60)
    print()
    print("Review the results above:")
    print("  ✅ = Check passed")
    print("  ❌ = Check failed (review required)")
    print()
    print("Next Steps:")
    print("1. Fix any ❌ items if found")
    print("2. Test in PAPER mode")
    print("3. Verify all exit reasons work correctly")
    print("4. Check Telegram notifications")
    print("5. Review trade reports for complete data")
    print()

if __name__ == "__main__":
    main()
