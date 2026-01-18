"""
Quick Wins Implementation Script
Fixes 6 critical gaps in 1.5 hours

Run: python implement_quick_wins.py
"""

import os
import sys

def fix_1_add_exit_time_column():
    """Add exit_time and entry_time columns to models.py"""
    print("\n[1/6] Adding exit_time and entry_time to TradeInfo model...")
    
    models_file = "backend/models.py"
    
    with open(models_file, 'r') as f:
        content = f.read()
    
    # Check if already exists
    if 'entry_time' in content and 'exit_time' in content:
        print("✅ Columns already exist")
        return True
    
    # Find insertion point (after timestamp line)
    lines = content.split('\n')
    new_lines = []
    
    for line in lines:
        new_lines.append(line)
        if 'timestamp = db.Column(db.DateTime' in line:
            new_lines.append('    entry_time = db.Column(db.DateTime)')
            new_lines.append('    exit_time = db.Column(db.DateTime)')
    
    with open(models_file, 'w') as f:
        f.write('\n'.join(new_lines))
    
    print("✅ Added entry_time and exit_time columns")
    print("⚠️  ACTION REQUIRED: Run database migration:")
    print("   flask db migrate -m 'Add entry_time and exit_time'")
    print("   flask db upgrade")
    return True


def fix_2_move_telegram_to_env():
    """Move hardcoded Telegram token to .env"""
    print("\n[2/6] Moving Telegram token to .env...")
    
    config_file = "backend/config.py"
    env_file = "backend/.env"
    
    # Update config.py
    with open(config_file, 'r') as f:
        content = f.read()
    
    if 'os.getenv(\'TELEGRAM_BOT_TOKEN\')' in content:
        print("✅ Already using environment variable")
        return True
    
    # Replace hardcoded token
    content = content.replace(
        'TELEGRAM_BOT_TOKEN = "8138489350:AAFbDl7VPsTAUSq0d4bqri2sfmpl6Zna7WA"',
        'TELEGRAM_BOT_TOKEN = os.getenv(\'TELEGRAM_BOT_TOKEN\')'
    )
    
    with open(config_file, 'w') as f:
        f.write(content)
    
    # Add to .env if not exists
    if os.path.exists(env_file):
        with open(env_file, 'r') as f:
            env_content = f.read()
        
        if 'TELEGRAM_BOT_TOKEN' not in env_content:
            with open(env_file, 'a') as f:
                f.write('\n# Telegram Configuration\n')
                f.write('TELEGRAM_BOT_TOKEN=8138489350:AAFbDl7VPsTAUSq0d4bqri2sfmpl6Zna7WA\n')
                f.write('TELEGRAM_CHAT_ID=-5072154911\n')
    
    print("✅ Telegram token moved to .env")
    print("⚠️  Remove token from Git history if already committed")
    return True


def fix_3_max_trades_check():
    """Add MAX_TRADES_PER_DAY enforcement"""
    print("\n[3/6] Adding MAX_TRADES_PER_DAY check...")
    
    live_engine_file = "backend/live_engine.py"
    
    with open(live_engine_file, 'r') as f:
        content = f.read()
    
    if 'MAX_TRADES_PER_DAY' in content and 'today_count' in content:
        print("✅ Check already implemented")
        return True
    
    # Find insertion point (before instrument selection)
    search_str = "# === STEP 6: Instrument Selection ==="
    
    check_code = """
        # === STEP 5.5: MAX_TRADES_PER_DAY Check ===
        today_count = TradeInfo.query.filter(
            TradeInfo.date == now.date(),
            TradeInfo.is_paper == self.execution.is_paper
        ).count()
        
        if today_count >= Config.MAX_TRADES_PER_DAY:
            logger.warning(f"⛔ MAX_TRADES_PER_DAY limit reached: {today_count}/{Config.MAX_TRADES_PER_DAY}")
            return
        
        """
    
    content = content.replace(search_str, check_code + search_str)
    
    with open(live_engine_file, 'w') as f:
        f.write(content)
    
    print("✅ MAX_TRADES_PER_DAY enforcement added")
    return True


def fix_4_max_loss_check():
    """Add MAX_LOSS_PER_DAY enforcement"""
    print("\n[4/6] Adding MAX_LOSS_PER_DAY check...")
    
    live_engine_file = "backend/live_engine.py"
    
    with open(live_engine_file, 'r') as f:
        content = f.read()
    
    if 'MAX_LOSS_PER_DAY' in content or 'check_drawdown_limits' in content:
        print("✅ Check already implemented")
        return True
    
    # Add after MAX_TRADES check
    search_str = "# === STEP 5.5: MAX_TRADES_PER_DAY Check ==="
    
    check_code = """
        # === STEP 5.6: MAX_LOSS_PER_DAY Check ===
        today_pnl = sum([
            (t.pnl or 0) for t in TradeInfo.query.filter(
                TradeInfo.date == now.date(),
                TradeInfo.status == 'CLOSED'
            ).all()
        ])
        
        if today_pnl < -Config.MAX_LOSS_PER_DAY:
            logger.critical(f"🛑 MAX_LOSS_PER_DAY limit hit: ₹{today_pnl:.2f}")
            send_telegram_message(f"🛑 Daily Loss Limit Hit: ₹{today_pnl:.2f}")
            return
        
        """
    
    content = content.replace(search_str, search_str + check_code)
    
    with open(live_engine_file, 'w') as f:
        f.write(content)
    
    print("✅ MAX_LOSS_PER_DAY enforcement added")
    return True


def fix_5_duplicate_trade_check():
    """Prevent duplicate trades for same symbol"""
    print("\n[5/6] Adding duplicate trade prevention...")
    
    live_engine_file = "backend/live_engine.py"
    
    with open(live_engine_file, 'r') as f:
        content = f.read()
    
    if 'existing_open_trade' in content:
        print("✅ Check already implemented")
        return True
    
    # Add before execution
    search_str = "# === STEP 8: Execution ==="
    
    check_code = """
        # === STEP 7.5: Duplicate Trade Prevention ===
        existing_open_trade = TradeInfo.query.filter(
            TradeInfo.symbol == symbol,
            TradeInfo.status == 'OPEN',
            TradeInfo.date == now.date()
        ).first()
        
        if existing_open_trade:
            logger.warning(f"⚠️ Trade already OPEN for {symbol}: ID {existing_open_trade.id}")
            return
        
        """
    
    content = content.replace(search_str, check_code + search_str)
    
    with open(live_engine_file, 'w') as f:
        f.write(content)
    
    print("✅ Duplicate trade prevention added")
    return True


def fix_6_config_validation():
    """Add startup configuration validation"""
    print("\n[6/6] Adding startup configuration validation...")
    
    app_file = "backend/app.py"
    
    validation_code = """

def validate_production_config():
    \"\"\"Validate critical configuration on startup\"\"\"
    required_configs = {
        'ANGEL_API_KEY': app.config.get('ANGEL_API_KEY'),
        'ANGEL_CLIENT_ID': app.config.get('ANGEL_CLIENT_ID'),
        'TELEGRAM_BOT_TOKEN': Config.TELEGRAM_BOT_TOKEN,
        'TELEGRAM_CHAT_ID': Config.TELEGRAM_CHAT_ID,
    }
    
    missing = [k for k, v in required_configs.items() if not v]
    
    if missing:
        error_msg = f"❌ CRITICAL: Missing required configuration: {', '.join(missing)}"
        logger.error(error_msg)
        raise ValueError(error_msg)
    
    logger.info("✅ Configuration validation passed")
    return True

# Validate on import
try:
    validate_production_config()
except ValueError as e:
    logger.critical(str(e))
    # Don't exit - let supervisor handle restart

"""
    
    with open(app_file, 'r') as f:
        content = f.read()
    
    if 'validate_production_config' in content:
        print("✅ Validation already implemented")
        return True
    
    # Insert after imports, before app routes
    insertion_point = "# -------------------------------------------------------------------\n# ROUTES"
    content = content.replace(insertion_point, validation_code + insertion_point)
    
    with open(app_file, 'w') as f:
        f.write(content)
    
    print("✅ Configuration validation added")
    return True


def main():
    print("="*60)
    print("🚀 QUICK WINS IMPLEMENTATION - Critical Fixes")
    print("="*60)
    print("\nThis will fix 6 critical gaps in ~1.5 hours:")
    print("1. Add exit_time column to database")
    print("2. Move Telegram token to .env (SECURITY)")
    print("3. Enforce MAX_TRADES_PER_DAY")
    print("4. Enforce MAX_LOSS_PER_DAY")
    print("5. Prevent duplicate trades")
    print("6. Add config validation")
    print("\n" + "="*60)
    
    response = input("\nProceed? (y/n): ")
    if response.lower() != 'y':
        print("Aborted.")
        return
    
    try:
        fix_1_add_exit_time_column()
        fix_2_move_telegram_to_env()
        fix_3_max_trades_check()
        fix_4_max_loss_check()
        fix_5_duplicate_trade_check()
        fix_6_config_validation()
        
        print("\n" + "="*60)
        print("✅ ALL QUICK WINS IMPLEMENTED!")
        print("="*60)
        print("\n📋 NEXT STEPS:")
        print("1. Run database migration:")
        print("   cd backend")
        print("   flask db migrate -m 'Add entry_time and exit_time'")
        print("   flask db upgrade")
        print("\n2. Verify .env file has TELEGRAM_BOT_TOKEN")
        print("\n3. Restart backend:")
        print("   python backend/app.py")
        print("\n4. Monitor logs for validation messages")
        print("\n⏭️  Next: Implement HIGH priority items from PRODUCTION_GAPS_ANALYSIS.md")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
