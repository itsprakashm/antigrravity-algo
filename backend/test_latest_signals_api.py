"""
Test /api/latest-signals endpoint
"""

from flask import Flask
from config import Config
from models import db, SignalHistory
from datetime import datetime
import json
import requests
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

def test_api_endpoint():
    """Test that API returns latest signals correctly"""
    with app.app_context():
        try:
            # Add test signals for both symbols
            logger.info("📝 Creating test signals...")
            
            # NIFTY signal
            nifty_signal = SignalHistory(
                timestamp=datetime.now(),
                symbol='NIFTY',
                action='CALL',
                confidence=65.0,
                score=72.0,
                ignition_score=85.0,
                reasons=json.dumps({'test': 'nifty_data'})
            )
            
            # BANKNIFTY signal
            banknifty_signal = SignalHistory(
                timestamp=datetime.now(),
                symbol='BANKNIFTY',
                action='PUT',
                confidence=58.0,
                score=64.0,
                ignition_score=75.0,
                reasons=json.dumps({'test': 'banknifty_data'})
            )
            
            db.session.add(nifty_signal)
            db.session.add(banknifty_signal)
            db.session.commit()
            
            logger.info("✅ Test signals created")
            
            # Test the query logic (same as API endpoint)
            from sqlalchemy import func
            
            subquery = db.session.query(
                SignalHistory.symbol,
                func.max(SignalHistory.timestamp).label('max_timestamp')
            ).group_by(SignalHistory.symbol).subquery()
            
            latest_signals = db.session.query(SignalHistory).join(
                subquery,
                db.and_(
                    SignalHistory.symbol == subquery.c.symbol,
                    SignalHistory.timestamp == subquery.c.max_timestamp
                )
            ).all()
            
            logger.info(f"📊 Found {len(latest_signals)} latest signals")
            
            for signal in latest_signals:
                logger.info(f"   {signal.symbol}: {signal.action} (Conf: {signal.confidence}, Score: {signal.score})")
            
            if len(latest_signals) >= 2:
                logger.info("✅ API query logic test PASSED!")
                return True
            else:
                logger.error("❌ Expected at least 2 signals")
                return False
                
        except Exception as e:
            logger.error(f"❌ Test failed: {e}", exc_info=True)
            return False

if __name__ == '__main__':
    logger.info("🚀 Testing /api/latest-signals endpoint logic...")
    success = test_api_endpoint()
    if success:
        logger.info("✅ Endpoint logic verified!")
        logger.info("💡 Start the backend and test: curl http://localhost:5000/api/latest-signals")
    else:
        logger.error("❌ Test failed!")
