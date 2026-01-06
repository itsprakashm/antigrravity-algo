from backend.app import app, instrument_master_resolver
from backend.models import TradeInfo
from datetime import datetime

with app.app_context():
    print("--- DIAGNOSTIC START ---")
    
    # 1. Check Token
    print("Checking NIFTY Token...")
    token = instrument_master_resolver.get_futures_token('NIFTY')
    print(f"NIFTY Token: {token}")
    
    # 2. Check Active Trades
    print("Checking Active NIFTY Trades...")
    today = datetime.now().date()
    trade = TradeInfo.query.filter(
        TradeInfo.symbol == 'NIFTY',
        TradeInfo.date == today,
        TradeInfo.status == 'OPEN'
    ).first()
    
    print(f"Active Trade Found: {trade}")
    if trade:
        print(f"Trade ID: {trade.id}, Status: {trade.status}")

    print("--- DIAGNOSTIC END ---")
