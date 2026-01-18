"""
Close stale trade via API
"""
import requests

# Get open positions
response = requests.get('http://localhost:5000/positions')
positions = response.json()

print("=" * 60)
print("OPEN POSITIONS")
print("=" * 60)

if positions['positions']:
    for pos in positions['positions']:
        print(f"\nTrade ID: {pos['id']}")
        print(f"  Symbol: {pos['symbol']}")
        print(f"  Trading Symbol: {pos['trading_symbol']}")
        print(f"  Entry Price: ₹{pos['entry_price']}")
        print(f"  Quantity: {pos['qty']}")
        print(f"  Current LTP: ₹{pos['ltp']}")
        print(f"  P&L: ₹{pos['pnl']}")
    
    print("\n" + "=" * 60)
    trade_id = input("Enter Trade ID to close (or 'cancel'): ")
    
    if trade_id.lower() != 'cancel' and trade_id.isdigit():
        # We need to create an endpoint to close trades
        # For now, let's use a direct database approach
        print(f"\n⚠️ API endpoint for closing trades not available")
        print(f"Please use the dashboard or create a close-trade endpoint")
    else:
        print("\n❌ Cancelled")
else:
    print("\n✅ No open positions")

print("\n" + "=" * 60)
