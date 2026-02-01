"""
Debug Script: Check WebSocket Option Subscription Status
"""
import sys
import os
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

from app import ws_price_service, instrument_resolver
from config import Config

print("="*60)
print("🔍 WEBSOCKET & INSTRUMENT DIAGNOSTICS")
print("="*60)

# 1. Check Futures Token
symbol = "NIFTY"
fut_token = Config.INSTRUMENTS[symbol]['token']
print(f"\n1️⃣ Futures Token for {symbol}: {fut_token}")

fut_price = ws_price_service.get_price(fut_token)
print(f"   Futures Price from WS: {fut_price}")

# 2. Get ATM Strike
if fut_price:
    from strategy import IntradayStrategy
    strategy = IntradayStrategy()
    atm_strike = strategy.get_atm_strike(fut_price, Config.INSTRUMENTS[symbol]['strike_step'])
    print(f"\n2️⃣ ATM Strike (from Futures {fut_price}): {atm_strike}")
    
    # 3. Get Expiry
    expiry = instrument_resolver.get_current_expiry(symbol)
    print(f"\n3️⃣ Current Expiry: {expiry}")
    
    # 4. Resolve Option Tokens
    print(f"\n4️⃣ Resolving Option Tokens:")
    
    ce_token = instrument_resolver.get_option_token(symbol, expiry, atm_strike, 'CE')
    pe_token = instrument_resolver.get_option_token(symbol, expiry, atm_strike, 'PE')
    
    print(f"   CE Token: {ce_token}")
    print(f"   PE Token: {pe_token}")
    
    # 5. Check if subscribed
    print(f"\n5️⃣ WebSocket Subscription Status:")
    
    if ce_token:
        ce_price = ws_price_service.get_price(ce_token)
        ce_symbol = instrument_resolver.get_trading_symbol_from_token(ce_token)
        print(f"   CE {atm_strike}: Symbol={ce_symbol}, Token={ce_token}, Price={ce_price}")
        if not ce_price:
            print(f"      ⚠️ WARNING: CE token {ce_token} NOT returning price from WebSocket!")
    
    if pe_token:
        pe_price = ws_price_service.get_price(pe_token)
        pe_symbol = instrument_resolver.get_trading_symbol_from_token(pe_token)
        print(f"   PE {atm_strike}: Symbol={pe_symbol}, Token={pe_token}, Price={pe_price}")
        if not pe_price:
            print(f"      ⚠️ WARNING: PE token {pe_token} NOT returning price from WebSocket!")
    
    # 6. Check all subscribed tokens
    print(f"\n6️⃣ All Subscribed Tokens (sample):")
    subscribed = ws_price_service.subscribed_tokens if hasattr(ws_price_service, 'subscribed_tokens') else []
    print(f"   Total Subscribed: {len(subscribed)}")
    print(f"   CE Token in list: {ce_token in subscribed if ce_token else 'N/A'}")
    print(f"   PE Token in list: {pe_token in subscribed if pe_token else 'N/A'}")

else:
    print("❌ Cannot proceed: Futures price unavailable")

print("\n" + "="*60)
