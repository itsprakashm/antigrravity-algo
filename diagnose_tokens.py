"""
Quick diagnostic script to check token matching
"""
import sys
sys.path.append('backend')

from app import app, instrument_resolver, ws_price_service

with app.app_context():
    # Get NIFTY futures token from resolver (what market_analysis uses)
    nifty_token = instrument_resolver.get_futures_token('NIFTY')
    bn_token = instrument_resolver.get_futures_token('BANKNIFTY')
    
    print(f"NIFTY Futures Token from DB: {nifty_token} (type: {type(nifty_token)})")
    print(f"BANKNIFTY Futures Token from DB: {bn_token} (type: {type(bn_token)})")
    
    # Get what WebSocket has
    print(f"\nWebSocket futures_tokens dict: {ws_price_service.futures_tokens}")
    
    # Check what's in prices dict
    ws_tokens = list(ws_price_service.prices.keys())[:20] if hasattr(ws_price_service, 'prices') else []
    print(f"\nFirst 20 tokens in WS prices: {ws_tokens}")
    
    # Check if the tokens match
    print(f"\nNIFTY token {nifty_token} in WS prices? {nifty_token in ws_price_service.prices}")
    print(f"BANKNIFTY token {bn_token} in WS prices? {bn_token in ws_price_service.prices}")
