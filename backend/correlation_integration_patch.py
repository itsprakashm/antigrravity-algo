"""
Correlation Integration Patch
Add this code to live_engine.py after line 611 (after duplicate order check)
"""

# === CORRELATION CHECK ===
# Prevent over-exposure when NIFTY and BANKNIFTY are highly correlated
try:
    # Get all open trades
    all_open_trades = TradeInfo.query.filter(
        TradeInfo.date == now.date(),
        TradeInfo.status == 'OPEN'
    ).all()
    
    # Check correlation risk
    can_trade_corr, corr_reason, correlation = self.correlation_analyzer.check_correlation_risk(
        symbol, df_5m, df_15m, all_open_trades
    )
    
    if not can_trade_corr:
        logger.warning(f"⚠️ CORRELATION BLOCK: {corr_reason}")
        return
    
    logger.info(f"📊 Correlation Check: {corr_reason}")
    
except Exception as e:
    logger.error(f"Correlation check error: {e}. Proceeding with trade.")
    correlation = 0.0
