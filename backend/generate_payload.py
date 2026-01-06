import logging
import json
import time
from flask import Flask
from config import Config
from auth_angel import AngelAuth
from models import db
from instrument_master_resolver import InstrumentMasterResolver
from atm_option_service import ATMOptionService

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ReqGenerator")

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

def generate_request():
    logger.info("Generating Comprehensive WebSocket Request...")
    
    # 1. Login (Need valid session for DB access if needed, but mostly for running the script context)
    # Actually, we just need app context for DB.
    
    tokens_spot = []
    tokens_nfo = []
    
    with app.app_context():
        resolver = InstrumentMasterResolver(app)
        atm_service = ATMOptionService()
        
        # --- A. SPOT INDICES (NSE / ExchangeType 1) ---
        # From Config
        nifty_spot = app.config['INSTRUMENTS']['NIFTY']['token']
        bn_spot = app.config['INSTRUMENTS']['BANKNIFTY']['token']
        
        tokens_spot.append(nifty_spot)
        tokens_spot.append(bn_spot)
        
        print(f"Spot Tokens: NIFTY={nifty_spot}, BANKNIFTY={bn_spot}")

        # --- B. FUTURES (NFO / ExchangeType 2) ---
        nifty_fut = resolver.get_futures_token('NIFTY')
        bn_fut = resolver.get_futures_token('BANKNIFTY')
        
        if nifty_fut: tokens_nfo.append(nifty_fut)
        if bn_fut: tokens_nfo.append(bn_fut)
        
        print(f"Futures Tokens: NIFTY={nifty_fut}, BANKNIFTY={bn_fut}")

        # --- C. ATM OPTIONS (NFO / ExchangeType 2) ---
        # We need strikeprices. For generation, we assume a rounded level based on recent market data 
        # OR we could fetch live if we logged in.
        # Let's use generic static values for the *Example Payload* request, 
        # or better: use what the resolver determines is "current ATM" if we can't fetch live price.
        # Since we can't rely on live price in this independent script without WebSocket,
        # We will manually set a reference price close to market (Jan 2025)
        # Nifty ~ 23500, BankNifty ~ 50000
        
        ref_nifty = 24000
        ref_bn = 52000
        
        nifty_atm = atm_service.calculate_atm_strike(ref_nifty, 'NIFTY')
        bn_atm = atm_service.calculate_atm_strike(ref_bn, 'BANKNIFTY')
        
        nifty_expiry = resolver.get_current_expiry('NIFTY')
        bn_expiry = resolver.get_current_expiry('BANKNIFTY')
        
        print(f"Ref ATM: NIFTY {nifty_atm} ({nifty_expiry}), BANKNIFTY {bn_atm} ({bn_expiry})")
        
        # CE
        n_ce = resolver.get_option_token('NIFTY', nifty_expiry, nifty_atm, 'CE')
        b_ce = resolver.get_option_token('BANKNIFTY', bn_expiry, bn_atm, 'CE')
        
        # PE
        n_pe = resolver.get_option_token('NIFTY', nifty_expiry, nifty_atm, 'PE')
        b_pe = resolver.get_option_token('BANKNIFTY', bn_expiry, bn_atm, 'PE')
        
        if n_ce: tokens_nfo.append(n_ce)
        if n_pe: tokens_nfo.append(n_pe)
        if b_ce: tokens_nfo.append(b_ce)
        if b_pe: tokens_nfo.append(b_pe)
        
        print(f"Option Tokens: {n_ce}, {n_pe}, {b_ce}, {b_pe}")

    # --- CONSTRUCT JSON ---
    payload = {
        "correlationID": "all_indices_fut_opt_req",
        "action": 1,
        "params": {
            "mode": 1,
            "tokenList": [
                {
                    "exchangeType": 1, # NSE Spot
                    "tokens": tokens_spot
                },
                {
                    "exchangeType": 2, # NFO Futures & Options
                    "tokens": tokens_nfo
                }
            ]
        }
    }
    
    # Save to file
    with open("final_ws_payload.json", "w") as f:
        json.dump(payload, f, indent=5)
        
    print("\nPayload saved to final_ws_payload.json")

if __name__ == "__main__":
    generate_request()
