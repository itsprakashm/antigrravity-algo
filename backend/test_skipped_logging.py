"""
Test Skipped Trade Logging
Simulates skipped trades and verifies database storage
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

def test_skipped_logging():
    """Test validity of skipped signal logging"""
    with app.app_context():
        try:
            # Create skipped signal manually (simulating live_engine logic)
            logger.info("📝 Creating skipped signal...")
            
            # 1. Low Confidence Skip
            low_conf_reasons = {
                'ignition': {'ignition_score': 60},
                'pcr_penalty': '-20pts: PCR Divergence',
                'total_score': 45
            }
            
            skipped_signal_1 = SignalHistory(
                timestamp=datetime.now(),
                symbol='NIFTY',
                action='SKIPPED',
                confidence=35.0, # < 45
                score=50.0,
                ignition_score=60.0,
                reasons=json.dumps({
                    **low_conf_reasons,
                    'skip_reason': 'Confidence 35.0 < threshold 45',
                    'original_action': 'CALL'
                })
            )
            
            # 2. Invalid Structure SL Skip
            invalid_sl_reasons = {
                'ignition': {'ignition_score': 80},
                'ignition_candle_low': 0 # Invalid
            }
            
            skipped_signal_2 = SignalHistory(
                timestamp=datetime.now(),
                symbol='BANKNIFTY',
                action='SKIPPED',
                confidence=70.0,
                score=75.0,
                ignition_score=80.0,
                reasons=json.dumps({
                    **invalid_sl_reasons,
                    'skip_reason': 'Invalid Structure SL: 0',
                    'original_action': 'PUT'
                })
            )
            
            db.session.add(skipped_signal_1)
            db.session.add(skipped_signal_2)
            db.session.commit()
            
            logger.info("✅ Skipped signals created")
            
            # Verify
            skipped = db.session.query(SignalHistory).filter_by(action='SKIPPED').all()
            logger.info(f"📊 Found {len(skipped)} SKIPPED signals in DB")
            
            for s in skipped:
                reasons = json.loads(s.reasons)
                logger.info(f"   Symbol: {s.symbol} | Skip Reason: {reasons.get('skip_reason')} | Orig Action: {reasons.get('original_action')}")
                
            if len(skipped) >= 2:
                logger.info("✅ Skipped trade logging verification PASSED!")
                return True
            else:
                logger.error("❌ Stats mismatch")
                return False
                
        except Exception as e:
            logger.error(f"❌ Test failed: {e}", exc_info=True)
            return False

if __name__ == '__main__':
    logger.info("🚀 Testing Skipped Trade Logging...")
    test_skipped_logging()
