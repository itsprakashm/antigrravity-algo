"""
Check and close stale open trades
"""
import sys
sys.path.insert(0, 'backend')

from models import db, TradeInfo
from flask import Flask
from config import ProductionConfig
from datetime import datetime, date

# Initialize Flask app and database
app = Flask(__name__)
app.config.from_object(ProductionConfig)
db.init_app(app)

with app.app_context():
    # Find all open trades
    open_trades = TradeInfo.query.filter_by(status='OPEN').all()
    
    print("=" * 60)
    print("OPEN TRADES CHECK")
    print("=" * 60)
    print(f"\nTotal open trades: {len(open_trades)}")
    
    if len(open_trades) == 0:
        print("\n✅ No open trades found")
    else:
        print("\nOpen trades details:")
        print("-" * 60)
        
        today = date.today()
        stale_trades = []
        
        for trade in open_trades:
            trade_date = trade.date if trade.date else trade.timestamp.date() if trade.timestamp else None
            is_stale = trade_date and trade_date < today
            
            print(f"\nTrade ID: {trade.id}")
            print(f"  Symbol: {trade.symbol}")
            print(f"  Trading Symbol: {trade.trading_symbol}")
            print(f"  Side: {trade.side}")
            print(f"  Entry Price: ₹{trade.entry_price}")
            print(f"  Quantity: {trade.quantity}")
            print(f"  Date: {trade_date}")
            print(f"  Timestamp: {trade.timestamp}")
            print(f"  Status: {'⚠️ STALE (past dated)' if is_stale else '✅ Today'}")
            
            if is_stale:
                stale_trades.append(trade)
        
        if stale_trades:
            print("\n" + "=" * 60)
            print(f"Found {len(stale_trades)} STALE trade(s) to close")
            print("=" * 60)
            
            response = input("\nDo you want to close these stale trades? (yes/no): ")
            
            if response.lower() in ['yes', 'y']:
                for trade in stale_trades:
                    print(f"\nClosing Trade ID {trade.id}...")
                    
                    # Close the trade
                    trade.status = 'CLOSED'
                    trade.exit_price = trade.entry_price  # Exit at entry price (no P&L)
                    trade.exit_reason = 'MANUAL_CLOSE_STALE_TRADE'
                    trade.pnl = 0  # No profit/loss
                    
                    db.session.commit()
                    print(f"  ✅ Trade ID {trade.id} closed successfully")
                
                print(f"\n✅ Successfully closed {len(stale_trades)} stale trade(s)")
            else:
                print("\n❌ Cancelled - no trades were closed")
        else:
            print("\n✅ All open trades are from today - no stale trades found")

print("\n" + "=" * 60)
