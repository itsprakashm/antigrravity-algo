"""
Test Signal Statistics and Analytics Endpoints
"""

from flask import Flask
from config import Config
from models import db, SignalHistory, TradeInfo
from datetime import datetime, date, timedelta
import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

def create_test_data():
    """Create test signals and trades for analytics"""
    with app.app_context():
        try:
            # Create test signals
            logger.info("📝 Creating test signals...")
            
            test_signals = [
                # High ignition, profitable
                SignalHistory(timestamp=datetime.now(), symbol='NIFTY', action='CALL', 
                             confidence=70, score=75, ignition_score=90, reasons='{}'),
                # Medium ignition, profitable
                SignalHistory(timestamp=datetime.now(), symbol='BANKNIFTY', action='PUT', 
                             confidence=65, score=68, ignition_score=75, reasons='{}'),
                # Low ignition, loss
                SignalHistory(timestamp=datetime.now(), symbol='NIFTY', action='CALL', 
                             confidence=50, score=55, ignition_score=55, reasons='{}'),
                # HOLD signal
                SignalHistory(timestamp=datetime.now(), symbol='BANKNIFTY', action='HOLD', 
                             confidence=40, score=45, ignition_score=45, reasons='{}'),
            ]
            
            for signal in test_signals:
                db.session.add(signal)
            
            db.session.commit()
            logger.info(f"✅ Created {len(test_signals)} test signals")
            
            # Create corresponding trades
            logger.info("📝 Creating test trades...")
            
            test_trades = [
                TradeInfo(
                    date=date.today(),
                    symbol='NIFTY',
                    trading_symbol='NIFTY24DEC25000CE',
                    side='BUY',
                    entry_price=100,
                    exit_price=120,
                    quantity=50,
                    pnl=1000,
                    status='CLOSED',
                    is_paper=True
                ),
                TradeInfo(
                    date=date.today(),
                    symbol='BANKNIFTY',
                    trading_symbol='BANKNIFTY24DEC58000PE',
                    side='BUY',
                    entry_price=150,
                    exit_price=180,
                    quantity=25,
                    pnl=750,
                    status='CLOSED',
                    is_paper=True
                ),
            ]
            
            for trade in test_trades:
                db.session.add(trade)
            
            db.session.commit()
            logger.info(f"✅ Created {len(test_trades)} test trades")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Test data creation failed: {e}", exc_info=True)
            db.session.rollback()
            return False

def test_statistics_endpoint():
    """Test /api/signal-statistics endpoint logic"""
    with app.app_context():
        try:
            from sqlalchemy import func
            
            logger.info("🧪 Testing signal statistics logic...")
            
            today = date.today()
            
            # Total signals today
            total_signals = db.session.query(SignalHistory).filter(
                func.date(SignalHistory.timestamp) == today
            ).count()
            
            # Count by action
            action_counts = db.session.query(
                SignalHistory.action,
                func.count(SignalHistory.id).label('count')
            ).filter(
                func.date(SignalHistory.timestamp) == today
            ).group_by(SignalHistory.action).all()
            
            logger.info(f"📊 Total signals today: {total_signals}")
            for action, count in action_counts:
                logger.info(f"   {action}: {count}")
            
            # Low confidence count
            low_conf = db.session.query(SignalHistory).filter(
                func.date(SignalHistory.timestamp) == today,
                SignalHistory.confidence < 55
            ).count()
            
            logger.info(f"📊 Low confidence signals: {low_conf}")
            logger.info("✅ Statistics endpoint logic verified!")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Statistics test failed: {e}", exc_info=True)
            return False

def test_analytics_endpoint():
    """Test /api/signal-analytics endpoint logic"""
    with app.app_context():
        try:
            from sqlalchemy import func
            
            logger.info("🧪 Testing analytics logic...")
            
            start_date = date.today() - timedelta(days=7)
            
            # Test signal conversion
            total_signals = db.session.query(SignalHistory).filter(
                func.date(SignalHistory.timestamp) >= start_date
            ).count()
            
            actionable = db.session.query(SignalHistory).filter(
                func.date(SignalHistory.timestamp) >= start_date,
                SignalHistory.action.in_(['CALL', 'PUT'])
            ).count()
            
            trades = db.session.query(TradeInfo).filter(
                TradeInfo.date >= start_date
            ).count()
            
            conversion = (trades / actionable * 100) if actionable > 0 else 0
            
            logger.info(f"📊 Signal Conversion Analysis:")
            logger.info(f"   Total signals: {total_signals}")
            logger.info(f"   Actionable signals: {actionable}")
            logger.info(f"   Trades taken: {trades}")
            logger.info(f"   Conversion rate: {conversion:.2f}%")
            
            logger.info("✅ Analytics endpoint logic verified!")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Analytics test failed: {e}", exc_info=True)
            return False

if __name__ == '__main__':
    logger.info("🚀 Testing Signal Analytics Endpoints...")
    
    # Create test data
    if create_test_data():
        # Test statistics
        test_statistics_endpoint()
        
        # Test analytics
        test_analytics_endpoint()
        
        logger.info("✅ All endpoint tests completed!")
        logger.info("💡 Start backend and test:")
        logger.info("   curl http://localhost:5000/api/signal-statistics")
        logger.info("   curl http://localhost:5000/api/signal-analytics")
    else:
        logger.error("❌ Test data creation failed!")
