"""
Close stale trade using the API
"""
import requests
import json

API_URL = 'http://localhost:5000'

# Get open positions
print("=" * 60)
print("FETCHING OPEN POSITIONS")
print("=" * 60)

response = requests.get(f'{API_URL}/positions')
positions = response.json()

if not positions['positions']:
    print("\n✅ No open positions found")
    exit(0)

print(f"\nFound {len(positions['positions'])} open position(s):\n")

for pos in positions['positions']:
    print(f"Trade ID: {pos['id']}")
    print(f"  Symbol: {pos['symbol']}")
    print(f"  Trading Symbol: {pos['trading_symbol']}")
    print(f"  Entry Price: ₹{pos['entry_price']}")
    print(f"  Quantity: {pos['qty']}")
    print(f"  Current LTP: ₹{pos['ltp']}")
    print(f"  Unrealized P&L: ₹{pos['pnl']:.2f}")
    print()

print("=" * 60)
trade_id = input("Enter Trade ID to close (or 'cancel'): ")

if trade_id.lower() == 'cancel':
    print("\n❌ Cancelled")
    exit(0)

if not trade_id.isdigit():
    print("\n❌ Invalid Trade ID")
    exit(1)

trade_id = int(trade_id)

# Confirm
confirm = input(f"\n⚠️  Are you sure you want to close Trade ID {trade_id}? (yes/no): ")

if confirm.lower() not in ['yes', 'y']:
    print("\n❌ Cancelled")
    exit(0)

# Close the trade
print(f"\n🔄 Closing Trade ID {trade_id}...")

response = requests.post(
    f'{API_URL}/close-trade/{trade_id}',
    json={
        'exit_reason': 'MANUAL_CLOSE_STALE_TRADE'
    }
)

if response.status_code == 200:
    result = response.json()
    print(f"\n✅ SUCCESS!")
    print(f"  Trade ID: {result['trade_id']}")
    print(f"  Symbol: {result['symbol']}")
    print(f"  P&L: ₹{result['pnl']:.2f}")
    print(f"  Exit Reason: {result['exit_reason']}")
else:
    error = response.json()
    print(f"\n❌ FAILED: {error.get('error', 'Unknown error')}")

print("\n" + "=" * 60)
