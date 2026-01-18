-- ============================================================================
-- ALGO TRADING DATABASE SCHEMA
-- ============================================================================
-- Database: algo_trading
-- Purpose: Store all trading data for analysis and reporting
-- Author: Senior Architect
-- Date: 2026-01-13
-- ============================================================================

USE algo_trading;

-- ============================================================================
-- 1. MARKET DATA TABLES
-- ============================================================================

-- Store real-time price data from WebSocket
CREATE TABLE IF NOT EXISTS market_prices (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME(3) NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    instrument_type ENUM('SPOT', 'FUTURES', 'CALL', 'PUT') NOT NULL,
    token VARCHAR(20) NOT NULL,
    trading_symbol VARCHAR(50),
    
    -- OHLC Data
    open DECIMAL(10, 2),
    high DECIMAL(10, 2),
    low DECIMAL(10, 2),
    close DECIMAL(10, 2),
    ltp DECIMAL(10, 2) NOT NULL,
    
    -- Volume Data
    volume BIGINT,
    oi BIGINT,  -- Open Interest
    
    -- Metadata
    exchange VARCHAR(10),
    
    INDEX idx_timestamp (timestamp),
    INDEX idx_symbol_timestamp (symbol, timestamp),
    INDEX idx_token (token)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Store 1-minute candles (aggregated from ticks)
CREATE TABLE IF NOT EXISTS candles_1m (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    token VARCHAR(20) NOT NULL,
    
    -- OHLCV
    open DECIMAL(10, 2) NOT NULL,
    high DECIMAL(10, 2) NOT NULL,
    low DECIMAL(10, 2) NOT NULL,
    close DECIMAL(10, 2) NOT NULL,
    volume BIGINT NOT NULL,
    
    -- Additional metrics
    vwap DECIMAL(10, 2),
    oi BIGINT,
    
    UNIQUE KEY unique_candle (symbol, token, timestamp),
    INDEX idx_symbol_timestamp (symbol, timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Store 5-minute candles
CREATE TABLE IF NOT EXISTS candles_5m (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    token VARCHAR(20) NOT NULL,
    
    -- OHLCV
    open DECIMAL(10, 2) NOT NULL,
    high DECIMAL(10, 2) NOT NULL,
    low DECIMAL(10, 2) NOT NULL,
    close DECIMAL(10, 2) NOT NULL,
    volume BIGINT NOT NULL,
    
    -- Additional metrics
    vwap DECIMAL(10, 2),
    oi BIGINT,
    
    UNIQUE KEY unique_candle (symbol, token, timestamp),
    INDEX idx_symbol_timestamp (symbol, timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Store 15-minute candles
CREATE TABLE IF NOT EXISTS candles_15m (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    token VARCHAR(20) NOT NULL,
    
    -- OHLCV
    open DECIMAL(10, 2) NOT NULL,
    high DECIMAL(10, 2) NOT NULL,
    low DECIMAL(10, 2) NOT NULL,
    close DECIMAL(10, 2) NOT NULL,
    volume BIGINT NOT NULL,
    
    -- Additional metrics
    vwap DECIMAL(10, 2),
    oi BIGINT,
    
    UNIQUE KEY unique_candle (symbol, token, timestamp),
    INDEX idx_symbol_timestamp (symbol, timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- 2. TECHNICAL INDICATORS
-- ============================================================================

-- Store calculated indicators
CREATE TABLE IF NOT EXISTS indicators (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    timeframe ENUM('1m', '5m', '15m', '1h', '1d') NOT NULL,
    
    -- Trend Indicators
    supertrend_value DECIMAL(10, 2),
    supertrend_direction TINYINT,  -- 1 = Bullish, -1 = Bearish
    ema_9 DECIMAL(10, 2),
    ema_21 DECIMAL(10, 2),
    
    -- Momentum Indicators
    rsi DECIMAL(5, 2),
    macd DECIMAL(10, 2),
    macd_signal DECIMAL(10, 2),
    macd_histogram DECIMAL(10, 2),
    
    -- Volatility Indicators
    atr DECIMAL(10, 2),
    bollinger_upper DECIMAL(10, 2),
    bollinger_middle DECIMAL(10, 2),
    bollinger_lower DECIMAL(10, 2),
    
    -- Volume Indicators
    volume_sma BIGINT,
    volume_ratio DECIMAL(5, 2),
    
    -- Other
    adx DECIMAL(5, 2),
    
    UNIQUE KEY unique_indicator (symbol, timeframe, timestamp),
    INDEX idx_symbol_timeframe (symbol, timeframe, timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- 3. MARKET METRICS
-- ============================================================================

-- Store PCR (Put-Call Ratio) data
CREATE TABLE IF NOT EXISTS pcr_data (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    expiry DATE NOT NULL,
    
    -- PCR Metrics
    pcr_value DECIMAL(5, 3) NOT NULL,
    total_call_oi BIGINT,
    total_put_oi BIGINT,
    total_call_volume BIGINT,
    total_put_volume BIGINT,
    
    -- Analysis
    bias ENUM('BULLISH', 'BEARISH', 'NEUTRAL'),
    signal_strength DECIMAL(5, 2),
    
    INDEX idx_symbol_timestamp (symbol, timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Store VIX (Volatility Index) data
CREATE TABLE IF NOT EXISTS vix_data (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    
    -- VIX Metrics
    vix_value DECIMAL(5, 2) NOT NULL,
    vix_change DECIMAL(5, 2),
    vix_change_pct DECIMAL(5, 2),
    
    -- Classification
    regime ENUM('VERY_LOW', 'LOW', 'NORMAL', 'ELEVATED', 'HIGH') NOT NULL,
    position_size_multiplier DECIMAL(3, 2),
    trade_allowed BOOLEAN,
    
    INDEX idx_timestamp (timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Store Option Greeks
CREATE TABLE IF NOT EXISTS option_greeks (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    strike DECIMAL(10, 2) NOT NULL,
    option_type ENUM('CE', 'PE') NOT NULL,
    expiry DATE NOT NULL,
    token VARCHAR(20),
    
    -- Greeks
    delta DECIMAL(6, 4),
    gamma DECIMAL(8, 6),
    theta DECIMAL(8, 4),
    vega DECIMAL(8, 4),
    iv DECIMAL(6, 2),  -- Implied Volatility
    
    -- Price Data
    ltp DECIMAL(10, 2),
    oi BIGINT,
    volume BIGINT,
    
    INDEX idx_symbol_strike (symbol, strike, option_type, timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- 4. TRADING SIGNALS & ANALYSIS
-- ============================================================================

-- Store signal generation events
CREATE TABLE IF NOT EXISTS trading_signals (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    
    -- Signal Details
    signal_type ENUM('BUY', 'SELL', 'WAIT') NOT NULL,
    confidence ENUM('HIGH', 'MEDIUM', 'LOW') NOT NULL,
    entry_score INT,
    
    -- Conditions Status
    supertrend_5m_status BOOLEAN,
    supertrend_15m_status BOOLEAN,
    rsi_status BOOLEAN,
    volume_status BOOLEAN,
    pcr_status BOOLEAN,
    vix_status BOOLEAN,
    market_regime_status BOOLEAN,
    
    -- Values at signal time
    price DECIMAL(10, 2),
    rsi_value DECIMAL(5, 2),
    pcr_value DECIMAL(5, 3),
    vix_value DECIMAL(5, 2),
    volume_ratio DECIMAL(5, 2),
    
    -- Reason
    signal_reason TEXT,
    blocking_conditions TEXT,
    
    -- Action Taken
    action_taken ENUM('TRADE_ENTERED', 'IGNORED', 'REJECTED') NOT NULL,
    rejection_reason TEXT,
    
    INDEX idx_symbol_timestamp (symbol, timestamp),
    INDEX idx_signal_type (signal_type, timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Store market analysis snapshots
CREATE TABLE IF NOT EXISTS market_snapshots (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    
    -- Price Data
    spot_price DECIMAL(10, 2),
    futures_price DECIMAL(10, 2),
    atm_strike INT,
    
    -- Support & Resistance
    resistance_2 DECIMAL(10, 2),
    resistance_1 DECIMAL(10, 2),
    pivot_point DECIMAL(10, 2),
    support_1 DECIMAL(10, 2),
    support_2 DECIMAL(10, 2),
    
    -- Trend
    trend ENUM('BULLISH', 'BEARISH', 'NEUTRAL'),
    trend_strength DECIMAL(5, 2),
    
    -- Market Regime
    market_regime VARCHAR(50),
    regime_reason TEXT,
    
    INDEX idx_symbol_timestamp (symbol, timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- 5. TRADE EXECUTION & TRACKING
-- ============================================================================

-- Enhanced trades table (extends existing)
CREATE TABLE IF NOT EXISTS trades_detailed (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    trade_date DATE NOT NULL,
    entry_timestamp DATETIME NOT NULL,
    exit_timestamp DATETIME,
    
    -- Instrument Details
    symbol VARCHAR(20) NOT NULL,
    instrument_token VARCHAR(20),
    trading_symbol VARCHAR(50),
    strike DECIMAL(10, 2),
    option_type ENUM('CE', 'PE'),
    expiry DATE,
    
    -- Trade Details
    side ENUM('BUY', 'SELL') NOT NULL,
    strategy_direction ENUM('BUY', 'SELL'),
    quantity INT NOT NULL,
    lot_size INT,
    
    -- Entry Data
    entry_price DECIMAL(10, 2) NOT NULL,
    entry_reason TEXT,
    entry_signal_score INT,
    entry_conditions JSON,  -- Store all conditions at entry
    
    -- Exit Data
    exit_price DECIMAL(10, 2),
    exit_reason VARCHAR(200),
    exit_conditions JSON,  -- Store all conditions at exit
    
    -- Targets & Stops
    initial_stop_loss DECIMAL(10, 2),
    initial_target DECIMAL(10, 2),
    trailing_sl DECIMAL(10, 2),
    breakeven_triggered BOOLEAN DEFAULT FALSE,
    max_profit DECIMAL(10, 2),
    max_loss DECIMAL(10, 2),
    
    -- P&L
    gross_pnl DECIMAL(10, 2),
    charges DECIMAL(10, 2) DEFAULT 0,
    net_pnl DECIMAL(10, 2),
    pnl_percentage DECIMAL(6, 2),
    
    -- Market Context at Entry
    entry_vix DECIMAL(5, 2),
    entry_pcr DECIMAL(5, 3),
    entry_trend VARCHAR(20),
    entry_rsi DECIMAL(5, 2),
    
    -- Market Context at Exit
    exit_vix DECIMAL(5, 2),
    exit_pcr DECIMAL(5, 3),
    exit_trend VARCHAR(20),
    exit_rsi DECIMAL(5, 2),
    
    -- Duration
    hold_duration_minutes INT,
    
    -- Status
    status ENUM('OPEN', 'CLOSED', 'CANCELLED') NOT NULL,
    is_paper BOOLEAN DEFAULT TRUE,
    
    -- Order IDs
    entry_order_id VARCHAR(50),
    exit_order_id VARCHAR(50),
    
    INDEX idx_trade_date (trade_date),
    INDEX idx_symbol (symbol),
    INDEX idx_status (status),
    INDEX idx_entry_timestamp (entry_timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Store trade lifecycle events
CREATE TABLE IF NOT EXISTS trade_events (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    trade_id BIGINT NOT NULL,
    timestamp DATETIME NOT NULL,
    event_type ENUM(
        'ENTRY', 
        'SL_UPDATE', 
        'TARGET_UPDATE', 
        'TRAILING_SL_HIT',
        'BREAKEVEN_TRIGGERED',
        'PARTIAL_EXIT',
        'FULL_EXIT',
        'MANUAL_INTERVENTION'
    ) NOT NULL,
    
    -- Event Data
    price DECIMAL(10, 2),
    description TEXT,
    metadata JSON,
    
    FOREIGN KEY (trade_id) REFERENCES trades_detailed(id),
    INDEX idx_trade_id (trade_id),
    INDEX idx_timestamp (timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- 6. PERFORMANCE ANALYTICS
-- ============================================================================

-- Daily performance summary
CREATE TABLE IF NOT EXISTS daily_performance (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    trade_date DATE NOT NULL UNIQUE,
    
    -- Trade Statistics
    total_trades INT DEFAULT 0,
    winning_trades INT DEFAULT 0,
    losing_trades INT DEFAULT 0,
    breakeven_trades INT DEFAULT 0,
    
    -- P&L
    gross_profit DECIMAL(12, 2) DEFAULT 0,
    gross_loss DECIMAL(12, 2) DEFAULT 0,
    net_pnl DECIMAL(12, 2) DEFAULT 0,
    
    -- Metrics
    win_rate DECIMAL(5, 2),
    profit_factor DECIMAL(6, 2),
    avg_win DECIMAL(10, 2),
    avg_loss DECIMAL(10, 2),
    largest_win DECIMAL(10, 2),
    largest_loss DECIMAL(10, 2),
    
    -- Risk Metrics
    max_drawdown DECIMAL(10, 2),
    sharpe_ratio DECIMAL(6, 3),
    
    -- Market Conditions
    avg_vix DECIMAL(5, 2),
    market_trend VARCHAR(20),
    
    INDEX idx_trade_date (trade_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Missed opportunities tracking
CREATE TABLE IF NOT EXISTS missed_opportunities (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    
    -- Opportunity Details
    signal_type ENUM('BUY', 'SELL') NOT NULL,
    entry_price DECIMAL(10, 2),
    potential_exit_price DECIMAL(10, 2),
    potential_pnl DECIMAL(10, 2),
    
    -- Why Missed
    reason TEXT NOT NULL,
    blocking_condition VARCHAR(100),
    
    -- Market Context
    vix_value DECIMAL(5, 2),
    pcr_value DECIMAL(5, 3),
    entry_score INT,
    
    INDEX idx_timestamp (timestamp),
    INDEX idx_symbol (symbol)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- 7. SYSTEM LOGS & MONITORING
-- ============================================================================

-- WebSocket connection logs
CREATE TABLE IF NOT EXISTS websocket_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    event_type ENUM('CONNECT', 'DISCONNECT', 'SUBSCRIBE', 'UNSUBSCRIBE', 'ERROR') NOT NULL,
    
    -- Details
    connection_status VARCHAR(50),
    subscribed_tokens INT,
    error_message TEXT,
    metadata JSON,
    
    INDEX idx_timestamp (timestamp),
    INDEX idx_event_type (event_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- API rate limiter logs
CREATE TABLE IF NOT EXISTS rate_limiter_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    api_type ENUM('HISTORICAL', 'MARKET_DATA', 'ORDER') NOT NULL,
    
    -- Stats
    requests_made INT,
    requests_delayed INT,
    rate_limits_hit INT,
    
    -- Current Rates
    rate_per_second DECIMAL(5, 2),
    rate_per_minute INT,
    rate_per_hour INT,
    
    INDEX idx_timestamp (timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- System errors log
CREATE TABLE IF NOT EXISTS error_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    severity ENUM('INFO', 'WARNING', 'ERROR', 'CRITICAL') NOT NULL,
    
    -- Error Details
    module VARCHAR(100),
    error_type VARCHAR(100),
    error_message TEXT,
    stack_trace TEXT,
    
    -- Context
    symbol VARCHAR(20),
    trade_id BIGINT,
    
    INDEX idx_timestamp (timestamp),
    INDEX idx_severity (severity)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- 8. VIEWS FOR REPORTING
-- ============================================================================

-- View: Recent trades with full context
CREATE OR REPLACE VIEW v_recent_trades AS
SELECT 
    t.id,
    t.trade_date,
    t.entry_timestamp,
    t.exit_timestamp,
    t.symbol,
    t.trading_symbol,
    t.side,
    t.entry_price,
    t.exit_price,
    t.net_pnl,
    t.pnl_percentage,
    t.exit_reason,
    t.hold_duration_minutes,
    t.entry_vix,
    t.entry_pcr,
    t.entry_trend,
    t.status
FROM trades_detailed t
ORDER BY t.entry_timestamp DESC
LIMIT 100;

-- View: Daily summary
CREATE OR REPLACE VIEW v_daily_summary AS
SELECT 
    dp.*,
    COUNT(t.id) as actual_trades
FROM daily_performance dp
LEFT JOIN trades_detailed t ON t.trade_date = dp.trade_date
GROUP BY dp.trade_date
ORDER BY dp.trade_date DESC;

-- View: Signal effectiveness
CREATE OR REPLACE VIEW v_signal_effectiveness AS
SELECT 
    DATE(timestamp) as signal_date,
    signal_type,
    confidence,
    COUNT(*) as total_signals,
    SUM(CASE WHEN action_taken = 'TRADE_ENTERED' THEN 1 ELSE 0 END) as trades_taken,
    SUM(CASE WHEN action_taken = 'IGNORED' THEN 1 ELSE 0 END) as ignored,
    AVG(entry_score) as avg_score
FROM trading_signals
GROUP BY DATE(timestamp), signal_type, confidence
ORDER BY signal_date DESC;

-- ============================================================================
-- INDEXES FOR PERFORMANCE
-- ============================================================================

-- Additional composite indexes for common queries
CREATE INDEX idx_trades_date_symbol ON trades_detailed(trade_date, symbol);
CREATE INDEX idx_trades_status_date ON trades_detailed(status, trade_date);
CREATE INDEX idx_signals_date_type ON trading_signals(DATE(timestamp), signal_type);
CREATE INDEX idx_candles_symbol_time ON candles_5m(symbol, timestamp DESC);

-- ============================================================================
-- END OF SCHEMA
-- ============================================================================
