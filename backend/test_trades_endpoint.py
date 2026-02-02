"""
Test /trades endpoint logic
"""

from flask import Flask, jsonify, request
from config import Config
from models import db, TradeInfo, InstrumentMaster
from datetime import datetime, date
import logging
from app import app  # Import app to get the context

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_get_trades_logic():
    """Test get_trades logic with mock data in DB"""
    with app.app_context():
        try:
            logger.info("📝 Creating test data for trades...")
            
            # Create Instrument Master entry
            token = "12345"
            instrument = InstrumentMaster(
                token=token,
                symbol="NIFTY",
                name="NIFTY 25000 CE",
                expiry=date(2025, 12, 24),
                strike=25000.0,
                instrument_type="CE",
                lot_size=50,
                exchange="NFO"
            )
            db.session.merge(instrument) # Merge to avoid PK error
            
            # Create Trade Info entry
            trade = TradeInfo(
                date=date.today(),
                symbol="NIFTY",
                trading_symbol="NIFTY24DEC25000CE",
                instrument_token=token,
                side="BUY",
                entry_price=100.0,
                exit_price=120.0,
                quantity=50,
                pnl=1000.0,
                status="CLOSED",
                exit_reason="Target Hit"
            )
            db.session.add(trade)
            db.session.commit()
            
            logger.info("✅ Test data created")
            
            # --- SIMULATE ENDPOINT LOGIC ---
            # We can't easily call the route function directly without request context if it uses request.args
            # So we will replicate the query logic to verify it works exactly as written in app.py
            
            query = db.session.query(TradeInfo, InstrumentMaster).outerjoin(
                InstrumentMaster, 
                TradeInfo.instrument_token == InstrumentMaster.token
            ).filter(TradeInfo.date == date.today())
            
            trades_data = query.all()
            
            logger.info(f"📊 Found {len(trades_data)} trades via Join")
            
            # DEBUG: Print all tokens
            all_insts = InstrumentMaster.query.all()
            logger.info(f"DEBUG: InstrumentMaster tokens: {[i.token for i in all_insts]}")
            all_trades = TradeInfo.query.all()
            logger.info(f"DEBUG: TradeInfo tokens: {[t.instrument_token for t in all_trades]}")
            
            for trade_row, inst_row in trades_data:
                logger.info(f"   Trading Symbol: {trade_row.trading_symbol}")
                logger.info(f"   Trade Token: {trade_row.instrument_token}")
                if inst_row:
                    logger.info(f"   Master Token: {inst_row.token}")
                    logger.info(f"   Strike (from Master): {inst_row.strike}")
                    logger.info(f"   Expiry (from Master): {inst_row.expiry}")
                else:
                    logger.warning("   ❌ InstrumentMaster row is NONE. Join failed.")
                
                if inst_row and inst_row.strike == 25000.0 and inst_row.instrument_type == 'CE':
                    logger.info("✅ Join successful! Details retrieved correctly.")
                    return True
                else:
                    logger.error("❌ Join failed to retrieve details")
                    
            return False
            
        except Exception as e:
            logger.error(f"❌ Test failed: {e}", exc_info=True)
            db.session.rollback()
            return False

if __name__ == '__main__':
    logger.info("🚀 Testing /trades endpoint logic...")
    test_get_trades_logic()
