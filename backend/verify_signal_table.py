"""
Verify SignalHistory table creation
"""

from flask import Flask
from config import Config
from models import db, SignalHistory
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

with app.app_context():
    try:
        # Check if table exists
        inspector = db.inspect(db.engine)
        tables = inspector.get_table_names()
        
        logger.info(f"📋 All tables in database: {tables}")
        
        if 'signal_history' in tables:
            logger.info("✅ signal_history table EXISTS")
            
            # Show table structure
            columns = inspector.get_columns('signal_history')
            logger.info(f"📋 Table structure ({len(columns)} columns):")
            for col in columns:
                logger.info(f"   - {col['name']}: {col['type']}")
                
            # Try to query the table
            count = db.session.query(SignalHistory).count()
            logger.info(f"📊 Current records in signal_history: {count}")
        else:
            logger.error("❌ signal_history table NOT FOUND")
            
    except Exception as e:
        logger.error(f"❌ Verification failed: {e}", exc_info=True)
