"""
Test Signal Persistence
Simulates signal generation and verifies database storage
"""

from flask import Flask
from config import Config
from models import db, SignalHistory
from datetime import datetime
import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

def test_signal_persistence():
    """Test that signals are saved correctly to database"""
    with app.app_context():
        try:
            # Clear existing test data
            logger.info("🧹 Clearing existing test signals...")
            db.session.query(SignalHistory).delete()
            db.session.commit()
            
            # Create test signal (simulating what live_engine does)
            logger.info("📝 Creating test signal...")
            
            test_reasons = {
                'total_score': 72,
                'ignition': {
                    'ignition_score': 85,
                    'range_blast': True,
                    'vol_blast': True,
                    'body_strong': True,
                    'time_ok': True,
                    'direction': 'CALL'
                },
                'direction_alignment': True,
                'mqs_direction': 'BUY',
                'ignition_direction': 'CALL'
            }
            
            signal_record = SignalHistory(
                timestamp=datetime.now(),
                symbol='NIFTY',
                action='CALL',
                confidence=65.0,
                score=72.0,
                ignition_score=test_reasons.get('ignition', {}).get('ignition_score', 0),
                reasons=json.dumps(test_reasons, default=str)
            )
            
            db.session.add(signal_record)
            db.session.commit()
            
            logger.info("✅ Test signal saved successfully!")
            
            # Verify signal was saved
            logger.info("🔍 Verifying signal in database...")
            saved_signal = db.session.query(SignalHistory).filter_by(symbol='NIFTY').first()
            
            if saved_signal:
                logger.info("✅ Signal found in database!")
                logger.info(f"   ID: {saved_signal.id}")
                logger.info(f"   Symbol: {saved_signal.symbol}")
                logger.info(f"   Action: {saved_signal.action}")
                logger.info(f"   Confidence: {saved_signal.confidence}")
                logger.info(f"   Score: {saved_signal.score}")
                logger.info(f"   Ignition Score: {saved_signal.ignition_score}")
                logger.info(f"   Timestamp: {saved_signal.timestamp}")
                
                # Parse reasons JSON
                reasons_dict = json.loads(saved_signal.reasons)
                logger.info(f"   Reasons (parsed): {reasons_dict}")
                
                # Count total signals
                total_signals = db.session.query(SignalHistory).count()
                logger.info(f"📊 Total signals in database: {total_signals}")
                
                logger.info("✅ Signal persistence test PASSED!")
                return True
            else:
                logger.error("❌ Signal NOT found in database!")
                return False
                
        except Exception as e:
            logger.error(f"❌ Test failed: {e}", exc_info=True)
            db.session.rollback()
            return False

if __name__ == '__main__':
    logger.info("🚀 Starting signal persistence test...")
    success = test_signal_persistence()
    if success:
        logger.info("✅ All tests passed!")
    else:
        logger.error("❌ Tests failed!")
