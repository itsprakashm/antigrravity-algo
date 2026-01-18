
import logging
from datetime import datetime

# SQL Statements for Table Creation
CREATE_STOCKS_TABLE = """
CREATE TABLE IF NOT EXISTS swing_nifty_next_50_stocks (
    symbol VARCHAR(50) PRIMARY KEY,
    exchange VARCHAR(20) NOT NULL,
    token VARCHAR(50) NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
"""

CREATE_CANDLES_TABLE = """
CREATE TABLE IF NOT EXISTS swing_historical_candles (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    symbol VARCHAR(50) NOT NULL,
    `interval` VARCHAR(10) NOT NULL,
    timestamp DATETIME NOT NULL,
    open DECIMAL(20, 4),
    high DECIMAL(20, 4),
    low DECIMAL(20, 4),
    close DECIMAL(20, 4),
    volume BIGINT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY unique_candle (symbol, `interval`, timestamp),
    INDEX idx_listing (symbol, `interval`, timestamp)
);
"""

class SwingModels:
    def __init__(self, db_service):
        self.db = db_service
        self.logger = logging.getLogger(__name__)

    def init_tables(self):
        """Create necessary tables if they don't exist"""
        try:
            self.db.execute_query(CREATE_STOCKS_TABLE)
            self.db.execute_query(CREATE_CANDLES_TABLE)
            self.logger.info("✅ Swing trading tables initialized")
        except Exception as e:
            self.logger.error(f"❌ Failed to init tables: {e}")
            raise

    def upsert_stock(self, symbol, exchange, token):
        """Insert or Update Stock Metadata"""
        query = """
        INSERT INTO swing_nifty_next_50_stocks (symbol, exchange, token)
        VALUES (%s, %s, %s)
        ON DUPLICATE KEY UPDATE
        token = VALUES(token),
        exchange = VALUES(exchange)
        """
        self.db.execute_query(query, (symbol, exchange, token))

    def get_all_stocks(self):
        """Get all tracked stocks"""
        query = "SELECT * FROM swing_nifty_next_50_stocks"
        return self.db.execute_query(query, fetch=True)

    def insert_candles(self, candles_data):
        """
        Batch insert candles.
        candles_data: List of tuples/dicts matching the schema.
        Expects: (symbol, interval, timestamp, open, high, low, close, volume)
        """
        if not candles_data:
            return

        query = """
        INSERT IGNORE INTO swing_historical_candles 
        (symbol, `interval`, timestamp, open, high, low, close, volume)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        # Use executemany logic if available in DB service, otherwise loop?
        # mysql_service.execute_query uses cursor.execute which handles single params.
        # It doesn't seem to expose executemany explicitly but we can check.
        # The provided mysql_service.execute_query takes a tuple 'params'.
        # If we pass a list of tuples to cursor.executemany it is more efficient.
        # But 'execute_query' does 'cursor.execute'.
        # We might need to extend DB service or access connection directly for batch insert.
        
        conn = self.db.get_connection()
        if conn:
            try:
                cursor = conn.cursor()
                cursor.executemany(query, candles_data)
                conn.commit()
                cursor.close()
                conn.close()
                return len(candles_data)
            except Exception as e:
                self.logger.error(f"❌ Batch insert failed: {e}")
                if conn: conn.close()
                return 0
        return 0
