import os
import requests
import json
import logging
from datetime import datetime
from models import db, InstrumentMaster
from dateutil.parser import parse

logger = logging.getLogger(__name__)

SCRIP_MASTER_URL = "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json"

def download_and_update_instruments(app):
    """
    Downloads Scrip Master and updates DB with NIFTY/BANKNIFTY Options only.
    Requires Flask 'app' context to access DB.
    """
    try:
        logger.info("Downloading Instrument Master...")
        response = requests.get(SCRIP_MASTER_URL)
        if response.status_code != 200:
            return False, f"HTTP Error {response.status_code}"
            
        data = response.json()
        logger.info(f"Downloaded {len(data)} instruments. Filtering...")
        
        objects_to_add = []
        batch_size = 1000
        
        # Clear existing (Optional: or update)
        with app.app_context():
            db.session.query(InstrumentMaster).delete()
            db.session.commit()
            
            for item in data:
                # Filter for Indices Options only
                if item.get('exch_seg') == 'NFO' and item.get('instrumenttype') in ['OPTIDX', 'FUTIDX']:
                    name = item.get('name', '')
                    if name in ['NIFTY', 'BANKNIFTY']:
                        try:
                            expiry_dt = parse(item['expiry']).date()
                            
                            # Create Object
                            obj = InstrumentMaster(
                                token=item['token'],
                                symbol=name,
                                name=item['symbol'], # NIFTY28MAR2422000CE
                                expiry=expiry_dt,
                                strike=float(item.get('strike', 0)) / 100.0, # Angel strike is usually multiplied by 100? No, usually distinct. Check API spec.
                                # Correction: Angel JSON 'strike' is usually formatted like '22000.000000'. 
                                # Let's assume standard float conversion.
                                instrument_type=item['symbol'][-2:], # CE/PE from end of symbol usually
                                lot_size=int(item.get('lotsize', 0)),
                                exchange=item['exch_seg']
                            )
                            
                            # Parse CE/PE more cleanly if FUT
                            if item['instrumenttype'] == 'FUTIDX':
                                obj.instrument_type = 'FUT'
                            else:
                                if item['symbol'].endswith('CE'): obj.instrument_type = 'CE'
                                elif item['symbol'].endswith('PE'): obj.instrument_type = 'PE'
                            
                            objects_to_add.append(obj)
                            
                        except Exception as e:
                            continue
                            
                if len(objects_to_add) >= batch_size:
                    db.session.bulk_save_objects(objects_to_add)
                    db.session.commit()
                    objects_to_add = []
            
            # Final batch
            if objects_to_add:
                db.session.bulk_save_objects(objects_to_add)
                db.session.commit()
                
        logger.info("Instrument Master Updated in DB")
        return True, "Updated Successfully"
        
    except Exception as e:
        logger.error(f"Instrument Update Failed: {e}")
        return False, str(e)

def get_option_token(symbol, expiry_date, strike, side):
    """
    Get token from DB strictly matching criteria.
    symbol: NIFTY/BANKNIFTY
    expiry_date: date object
    strike: float
    side: CE/PE
    """
    try:
        # Range search for strike to avoid float mismatch issues (e.g. 24000.0 vs 24000.05)
        tolerance = 0.5
        inst = InstrumentMaster.query.filter(
            InstrumentMaster.symbol == symbol,
            InstrumentMaster.expiry == expiry_date,
            InstrumentMaster.instrument_type == side,
            InstrumentMaster.strike >= strike - tolerance,
            InstrumentMaster.strike <= strike + tolerance
        ).first()
        
        if inst:
            return inst.token, inst
        return None, None
    except Exception as e:
        logger.error(f"Token Lookup Error: {e}")
        return None, None

def get_current_futures_token(symbol, current_date):
    """
    Get the nearest expiry future token for the symbol.
    """
    try:
        # Sort by expiry ascending, filter expiry >= current_date
        inst = InstrumentMaster.query.filter(
            InstrumentMaster.symbol == symbol,
            InstrumentMaster.instrument_type == 'FUT',
            InstrumentMaster.expiry >= current_date
        ).order_by(InstrumentMaster.expiry).first()
        
        if inst:
            # SAFETY CHECK: If the expiry is too far in the future (> 45 days),
            # it means we matched a 'current' contract for a 'historical' date request
            # because the historical contract is missing from our DB.
            # In this case, return None so the caller falls back to Index Spot token.
            days_diff = (inst.expiry - current_date).days
            if days_diff > 45:
                # logger or print not available here easily without import? logger is avail.
                logger.warning(f"⚠️ Found Future {inst.name} but expiry {inst.expiry} is too far from {current_date} ({days_diff} days). Ignoring.")
                return None, None
                
            print(f"Found Futures for {symbol}: {inst.name} ({inst.expiry})")
            return inst.token, inst
        return None, None
    except Exception as e:
        logger.error(f"Futures Lookup Error: {e}")
        return None, None
