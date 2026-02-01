"""
Database Migration Script
Adds composite index for trade queries and updates schema
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from flask import Flask
from config import ProductionConfig
from models import db
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def migrate_database():
    """Apply schema changes for logic fixes"""
    app = Flask(__name__)
    app.config.from_object(ProductionConfig)
    
    with app.app_context():
        db.init_app(app)
        
        logger.info("🔧 Starting database migration...")
        
        try:
            # Check if index already exists
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            
            existing_indexes = [idx['name'] for idx in inspector.get_indexes('trades')]
            
            if 'idx_active_trades' not in existing_indexes:
                logger.info("📊 Creating composite index idx_active_trades...")
                from sqlalchemy import text
                db.session.execute(
                    text("""CREATE INDEX IF NOT EXISTS idx_active_trades 
                       ON trades (symbol, date, status, is_paper)""")
                )
                db.session.commit()
                logger.info("✅ Index created successfully")
            else:
                logger.info("✓ Index idx_active_trades already exists")
            
            logger.info("✅ Database migration completed successfully")
            
            # Print current schema info
            logger.info("\n📋 Current Trade Table Indexes:")
            for idx in inspector.get_indexes('trades'):
                logger.info(f"  - {idx['name']}: {idx['column_names']}")
            
        except Exception as e:
            logger.error(f"❌ Migration failed: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            raise

if __name__ == '__main__':
    migrate_database()
