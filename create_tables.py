"""
Create MySQL Tables
===================

This script creates all required tables in the algo_trading database.
"""

import mysql.connector
from mysql.connector import Error

# MySQL Configuration
MYSQL_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': '',
    'database': 'algo_trading'
}

# SQL statements to create tables
CREATE_TABLES = [
    # Market Prices Table
    """
    CREATE TABLE IF NOT EXISTS market_prices (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        timestamp DATETIME(3) NOT NULL,
        symbol VARCHAR(20) NOT NULL,
        instrument_type ENUM('SPOT', 'FUTURES', 'CALL', 'PUT') NOT NULL,
        token VARCHAR(20) NOT NULL,
        trading_symbol VARCHAR(50),
        open DECIMAL(10, 2),
        high DECIMAL(10, 2),
        low DECIMAL(10, 2),
        close DECIMAL(10, 2),
        ltp DECIMAL(10, 2) NOT NULL,
        volume BIGINT,
        oi BIGINT,
        exchange VARCHAR(10),
        INDEX idx_timestamp (timestamp),
        INDEX idx_symbol_timestamp (symbol, timestamp),
        INDEX idx_token (token)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    
    # 5-Minute Candles
    """
    CREATE TABLE IF NOT EXISTS candles_5m (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        timestamp DATETIME NOT NULL,
        symbol VARCHAR(20) NOT NULL,
        token VARCHAR(20) NOT NULL,
        open DECIMAL(10, 2) NOT NULL,
        high DECIMAL(10, 2) NOT NULL,
        low DECIMAL(10, 2) NOT NULL,
        close DECIMAL(10, 2) NOT NULL,
        volume BIGINT NOT NULL,
        vwap DECIMAL(10, 2),
        oi BIGINT,
        UNIQUE KEY unique_candle (symbol, token, timestamp),
        INDEX idx_symbol_timestamp (symbol, timestamp)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    
    # Indicators
    """
    CREATE TABLE IF NOT EXISTS indicators (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        timestamp DATETIME NOT NULL,
        symbol VARCHAR(20) NOT NULL,
        timeframe ENUM('1m', '5m', '15m', '1h', '1d') NOT NULL,
        supertrend_value DECIMAL(10, 2),
        supertrend_direction TINYINT,
        ema_9 DECIMAL(10, 2),
        ema_21 DECIMAL(10, 2),
        rsi DECIMAL(5, 2),
        macd DECIMAL(10, 2),
        macd_signal DECIMAL(10, 2),
        macd_histogram DECIMAL(10, 2),
        atr DECIMAL(10, 2),
        bollinger_upper DECIMAL(10, 2),
        bollinger_middle DECIMAL(10, 2),
        bollinger_lower DECIMAL(10, 2),
        volume_sma BIGINT,
        volume_ratio DECIMAL(5, 2),
        adx DECIMAL(5, 2),
        UNIQUE KEY unique_indicator (symbol, timeframe, timestamp),
        INDEX idx_symbol_timeframe (symbol, timeframe, timestamp)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    
    # PCR Data
    """
    CREATE TABLE IF NOT EXISTS pcr_data (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        timestamp DATETIME NOT NULL,
        symbol VARCHAR(20) NOT NULL,
        expiry DATE NOT NULL,
        pcr_value DECIMAL(5, 3) NOT NULL,
        total_call_oi BIGINT,
        total_put_oi BIGINT,
        total_call_volume BIGINT,
        total_put_volume BIGINT,
        bias ENUM('BULLISH', 'BEARISH', 'NEUTRAL'),
        signal_strength DECIMAL(5, 2),
        INDEX idx_symbol_timestamp (symbol, timestamp)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    
    # VIX Data
    """
    CREATE TABLE IF NOT EXISTS vix_data (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        timestamp DATETIME NOT NULL,
        vix_value DECIMAL(5, 2) NOT NULL,
        vix_change DECIMAL(5, 2),
        vix_change_pct DECIMAL(5, 2),
        regime ENUM('VERY_LOW', 'LOW', 'NORMAL', 'ELEVATED', 'HIGH') NOT NULL,
        position_size_multiplier DECIMAL(3, 2),
        trade_allowed BOOLEAN,
        INDEX idx_timestamp (timestamp)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    
    # Trading Signals
    """
    CREATE TABLE IF NOT EXISTS trading_signals (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        timestamp DATETIME NOT NULL,
        symbol VARCHAR(20) NOT NULL,
        signal_type ENUM('BUY', 'SELL', 'WAIT') NOT NULL,
        confidence ENUM('HIGH', 'MEDIUM', 'LOW') NOT NULL,
        entry_score INT,
        supertrend_5m_status BOOLEAN,
        supertrend_15m_status BOOLEAN,
        rsi_status BOOLEAN,
        volume_status BOOLEAN,
        pcr_status BOOLEAN,
        vix_status BOOLEAN,
        market_regime_status BOOLEAN,
        price DECIMAL(10, 2),
        rsi_value DECIMAL(5, 2),
        pcr_value DECIMAL(5, 3),
        vix_value DECIMAL(5, 2),
        volume_ratio DECIMAL(5, 2),
        signal_reason TEXT,
        blocking_conditions TEXT,
        action_taken ENUM('TRADE_ENTERED', 'IGNORED', 'REJECTED') NOT NULL,
        rejection_reason TEXT,
        INDEX idx_symbol_timestamp (symbol, timestamp),
        INDEX idx_signal_type (signal_type, timestamp)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    
    # Trades Detailed
    """
    CREATE TABLE IF NOT EXISTS trades_detailed (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        trade_date DATE NOT NULL,
        entry_timestamp DATETIME NOT NULL,
        exit_timestamp DATETIME,
        symbol VARCHAR(20) NOT NULL,
        instrument_token VARCHAR(20),
        trading_symbol VARCHAR(50),
        strike DECIMAL(10, 2),
        option_type ENUM('CE', 'PE'),
        expiry DATE,
        side ENUM('BUY', 'SELL') NOT NULL,
        strategy_direction ENUM('BUY', 'SELL'),
        quantity INT NOT NULL,
        lot_size INT,
        entry_price DECIMAL(10, 2) NOT NULL,
        entry_reason TEXT,
        entry_signal_score INT,
        entry_conditions JSON,
        exit_price DECIMAL(10, 2),
        exit_reason VARCHAR(200),
        exit_conditions JSON,
        initial_stop_loss DECIMAL(10, 2),
        initial_target DECIMAL(10, 2),
        trailing_sl DECIMAL(10, 2),
        breakeven_triggered BOOLEAN DEFAULT FALSE,
        max_profit DECIMAL(10, 2),
        max_loss DECIMAL(10, 2),
        gross_pnl DECIMAL(10, 2),
        charges DECIMAL(10, 2) DEFAULT 0,
        net_pnl DECIMAL(10, 2),
        pnl_percentage DECIMAL(6, 2),
        entry_vix DECIMAL(5, 2),
        entry_pcr DECIMAL(5, 3),
        entry_trend VARCHAR(20),
        entry_rsi DECIMAL(5, 2),
        exit_vix DECIMAL(5, 2),
        exit_pcr DECIMAL(5, 3),
        exit_trend VARCHAR(20),
        exit_rsi DECIMAL(5, 2),
        hold_duration_minutes INT,
        status ENUM('OPEN', 'CLOSED', 'CANCELLED') NOT NULL,
        is_paper BOOLEAN DEFAULT TRUE,
        entry_order_id VARCHAR(50),
        exit_order_id VARCHAR(50),
        INDEX idx_trade_date (trade_date),
        INDEX idx_symbol (symbol),
        INDEX idx_status (status),
        INDEX idx_entry_timestamp (entry_timestamp)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    
    # Daily Performance
    """
    CREATE TABLE IF NOT EXISTS daily_performance (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        trade_date DATE NOT NULL UNIQUE,
        total_trades INT DEFAULT 0,
        winning_trades INT DEFAULT 0,
        losing_trades INT DEFAULT 0,
        breakeven_trades INT DEFAULT 0,
        gross_profit DECIMAL(12, 2) DEFAULT 0,
        gross_loss DECIMAL(12, 2) DEFAULT 0,
        net_pnl DECIMAL(12, 2) DEFAULT 0,
        win_rate DECIMAL(5, 2),
        profit_factor DECIMAL(6, 2),
        avg_win DECIMAL(10, 2),
        avg_loss DECIMAL(10, 2),
        largest_win DECIMAL(10, 2),
        largest_loss DECIMAL(10, 2),
        max_drawdown DECIMAL(10, 2),
        sharpe_ratio DECIMAL(6, 3),
        avg_vix DECIMAL(5, 2),
        market_trend VARCHAR(20),
        INDEX idx_trade_date (trade_date)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    
    # Missed Opportunities
    """
    CREATE TABLE IF NOT EXISTS missed_opportunities (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        timestamp DATETIME NOT NULL,
        symbol VARCHAR(20) NOT NULL,
        signal_type ENUM('BUY', 'SELL') NOT NULL,
        entry_price DECIMAL(10, 2),
        potential_exit_price DECIMAL(10, 2),
        potential_pnl DECIMAL(10, 2),
        reason TEXT NOT NULL,
        blocking_condition VARCHAR(100),
        vix_value DECIMAL(5, 2),
        pcr_value DECIMAL(5, 3),
        entry_score INT,
        INDEX idx_timestamp (timestamp),
        INDEX idx_symbol (symbol)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """
]


def create_tables():
    """Create all tables"""
    try:
        print("Connecting to MySQL...")
        connection = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = connection.cursor()
        
        print(f"Creating {len(CREATE_TABLES)} tables...")
        
        for i, sql in enumerate(CREATE_TABLES, 1):
            try:
                cursor.execute(sql)
                table_name = sql.split('TABLE IF NOT EXISTS ')[1].split(' (')[0]
                print(f"  {i}. ✅ Created table: {table_name}")
            except Error as e:
                print(f"  {i}. ❌ Error: {e}")
        
        connection.commit()
        cursor.close()
        connection.close()
        
        print("\n✅ All tables created successfully!")
        return True
        
    except Error as e:
        print(f"❌ Error: {e}")
        return False


if __name__ == "__main__":
    print("="*60)
    print("Creating MySQL Tables")
    print("="*60)
    print()
    
    if create_tables():
        print("\nNext step: Run verify_mysql.py to test the setup")
    else:
        print("\nPlease check the error and try again")
