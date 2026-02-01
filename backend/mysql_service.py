"""
MySQL Database Service (Optional)
==================================
Handles all MySQL database operations for storing trading data.
System will work without MySQL if mysql-connector-python is not installed.
"""

# Optional MySQL Connector - System will work without it
try:
    import mysql.connector
    from mysql.connector import Error, pooling
    MYSQL_AVAILABLE = True
except ImportError:
    MYSQL_AVAILABLE = False
    # Create dummy classes to prevent NameError
    class Error(Exception):
        """Dummy MySQL Error class when mysql-connector-python not installed"""
        pass
    class pooling:
        """Dummy pooling class when mysql-connector-python not installed"""
        @staticmethod
        def MySQLConnectionPool(*args, **kwargs):
            return None
    
import logging
import json
from datetime import datetime, date
from typing import Optional, Dict, List, Any
from decimal import Decimal

logger = logging.getLogger(__name__)

if not MYSQL_AVAILABLE:
    logger.warning("⚠️ mysql-connector-python not installed. MySQL features disabled. Install with: pip install mysql-connector-python")


class MySQLService:
    """
    MySQL database service for trading data storage and analytics
    """
    
    def __init__(self, host='localhost', port=3306, database='algo_trading', 
                 user='root', password=''):
        """
        Initialize MySQL connection pool
        
        Args:
            host: MySQL host
            port: MySQL port
            database: Database name
            user: MySQL user
            password: MySQL password
        """
        if not MYSQL_AVAILABLE:
            logger.warning("⚠️ MySQL connector not available - MySQL service disabled")
            self.pool = None
            return
            
        self.config = {
            'host': host,
            'port': port,
            'database': database,
            'user': user,
            'password': password,
            'autocommit': True,
            'charset': 'utf8mb4',
            'use_unicode': True
        }
        
        try:
            # Create connection pool
            self.pool = pooling.MySQLConnectionPool(
                pool_name="trading_pool",
                pool_size=5,
                pool_reset_session=True,
                **self.config
            )
            logger.info(f"✅ MySQL connection pool created for {database}")
        except Error as e:
            logger.error(f"❌ MySQL connection pool creation failed: {e}")
            self.pool = None
    
    def get_connection(self):
        """Get connection from pool"""
        if not self.pool:
            return None
            
        try:
            return self.pool.get_connection()
        except Error as e:
            logger.error(f"❌ Failed to get connection from pool: {e}")
            return None
    
    def execute_query(self, query: str, params: tuple = None, fetch: bool = False):
        """
        Execute SQL query
        
        Args:
            query: SQL query
            params: Query parameters
            fetch: Whether to fetch results
            
        Returns:
            Results if fetch=True, else None
        """
        conn = self.get_connection()
        if not conn:
            return None
        
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute(query, params or ())
            
            if fetch:
                result = cursor.fetchall()
                cursor.close()
                conn.close()
                return result
            else:
                conn.commit()
                last_id = cursor.lastrowid
                cursor.close()
                conn.close()
                return last_id
                
        except Error as e:
            logger.error(f"❌ Query execution failed: {e}")
            logger.error(f"Query: {query}")
            if conn:
                conn.close()
            return None
    
    # ========================================================================
    # MARKET DATA STORAGE
    # ========================================================================
    
    def store_market_price(self, data: Dict):
        """Store real-time price data from WebSocket"""
        query = """
            INSERT INTO market_prices 
            (timestamp, symbol, instrument_type, token, trading_symbol, 
             open, high, low, close, ltp, volume, oi, exchange)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        params = (
            data.get('timestamp', datetime.now()),
            data.get('symbol'),
            data.get('instrument_type'),
            data.get('token'),
            data.get('trading_symbol'),
            data.get('open'),
            data.get('high'),
            data.get('low'),
            data.get('close'),
            data.get('ltp'),
            data.get('volume'),
            data.get('oi'),
            data.get('exchange')
        )
        
        return self.execute_query(query, params)
    
    def store_candle(self, timeframe: str, data: Dict):
        """Store candle data (1m, 5m, 15m)"""
        table_map = {
            '1m': 'candles_1m',
            '5m': 'candles_5m',
            '15m': 'candles_15m'
        }
        
        table = table_map.get(timeframe)
        if not table:
            logger.error(f"Invalid timeframe: {timeframe}")
            return None
        
        query = f"""
            INSERT INTO {table}
            (timestamp, symbol, token, open, high, low, close, volume, vwap, oi)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
            open=VALUES(open), high=VALUES(high), low=VALUES(low),
            close=VALUES(close), volume=VALUES(volume), vwap=VALUES(vwap), oi=VALUES(oi)
        """
        
        params = (
            data.get('timestamp'),
            data.get('symbol'),
            data.get('token'),
            data.get('open'),
            data.get('high'),
            data.get('low'),
            data.get('close'),
            data.get('volume'),
            data.get('vwap'),
            data.get('oi')
        )
        
        return self.execute_query(query, params)
    
    def get_latest_candle(self, symbol: str, timeframe: str) -> Optional[Dict]:
        """
        Get the most recent candle for a symbol/timeframe.
        
        Args:
            symbol: Symbol name (e.g., NIFTY)
            timeframe: '5m', '15m'
            
        Returns:
            Dict or None
        """
        table_map = {
            '1m': 'candles_1m',
            '5m': 'candles_5m',
            '15m': 'candles_15m'
        }
        table = table_map.get(timeframe)
        if not table:
            return None
            
        query = f"SELECT * FROM {table} WHERE symbol = %s ORDER BY timestamp DESC LIMIT 1"
        
        results = self.execute_query(query, (symbol,), fetch=True)
        return results[0] if results else None

    def get_recent_candles(self, symbol: str, timeframe: str, days: int = 5) -> List[Dict]:
        """
        Get recent candles for filling in-memory buffer info.
        
        Args:
            symbol: Symbol name
            timeframe: '5m', '15m'
            days: Number of days back to look
            
        Returns:
            List of candle dicts
        """
        table_map = {
            '1m': 'candles_1m',
            '5m': 'candles_5m',
            '15m': 'candles_15m'
        }
        table = table_map.get(timeframe)
        if not table:
            return []
            
        query = f"""
            SELECT * FROM {table} 
            WHERE symbol = %s 
            AND timestamp >= DATE_SUB(NOW(), INTERVAL %s DAY)
            ORDER BY timestamp ASC
        """
        
        return self.execute_query(query, (symbol, days), fetch=True) or []
    
    def store_indicators(self, data: Dict):
        """Store calculated technical indicators"""
        query = """
            INSERT INTO indicators
            (timestamp, symbol, timeframe, supertrend_value, supertrend_direction,
             ema_9, ema_21, rsi, macd, macd_signal, macd_histogram,
             atr, bollinger_upper, bollinger_middle, bollinger_lower,
             volume_sma, volume_ratio, adx)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
            supertrend_value=VALUES(supertrend_value),
            supertrend_direction=VALUES(supertrend_direction),
            rsi=VALUES(rsi), macd=VALUES(macd), atr=VALUES(atr)
        """
        
        params = (
            data.get('timestamp', datetime.now()),
            data.get('symbol'),
            data.get('timeframe'),
            data.get('supertrend_value'),
            data.get('supertrend_direction'),
            data.get('ema_9'),
            data.get('ema_21'),
            data.get('rsi'),
            data.get('macd'),
            data.get('macd_signal'),
            data.get('macd_histogram'),
            data.get('atr'),
            data.get('bollinger_upper'),
            data.get('bollinger_middle'),
            data.get('bollinger_lower'),
            data.get('volume_sma'),
            data.get('volume_ratio'),
            data.get('adx')
        )
        
        return self.execute_query(query, params)
    
    # ========================================================================
    # MARKET METRICS STORAGE
    # ========================================================================
    
    def store_pcr_data(self, data: Dict):
        """Store PCR (Put-Call Ratio) data"""
        query = """
            INSERT INTO pcr_data
            (timestamp, symbol, expiry, pcr_value, total_call_oi, total_put_oi,
             total_call_volume, total_put_volume, bias, signal_strength)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        params = (
            data.get('timestamp', datetime.now()),
            data.get('symbol'),
            data.get('expiry'),
            data.get('pcr_value'),
            data.get('total_call_oi'),
            data.get('total_put_oi'),
            data.get('total_call_volume'),
            data.get('total_put_volume'),
            data.get('bias'),
            data.get('signal_strength')
        )
        
        return self.execute_query(query, params)
    
    def store_vix_data(self, data: Dict):
        """Store VIX data"""
        query = """
            INSERT INTO vix_data
            (timestamp, vix_value, vix_change, vix_change_pct, regime,
             position_size_multiplier, trade_allowed)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        
        params = (
            data.get('timestamp', datetime.now()),
            data.get('vix_value'),
            data.get('vix_change'),
            data.get('vix_change_pct'),
            data.get('regime'),
            data.get('position_size_multiplier'),
            data.get('trade_allowed')
        )
        
        return self.execute_query(query, params)
    
    def store_option_greeks(self, data: Dict):
        """Store option Greeks data"""
        query = """
            INSERT INTO option_greeks
            (timestamp, symbol, strike, option_type, expiry, token,
             delta, gamma, theta, vega, iv, ltp, oi, volume)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        params = (
            data.get('timestamp', datetime.now()),
            data.get('symbol'),
            data.get('strike'),
            data.get('option_type'),
            data.get('expiry'),
            data.get('token'),
            data.get('delta'),
            data.get('gamma'),
            data.get('theta'),
            data.get('vega'),
            data.get('iv'),
            data.get('ltp'),
            data.get('oi'),
            data.get('volume')
        )
        
        return self.execute_query(query, params)
    
    # ========================================================================
    # TRADING SIGNALS STORAGE
    # ========================================================================
    
    def store_trading_signal(self, data: Dict):
        """Store trading signal generation event"""
        query = """
            INSERT INTO trading_signals
            (timestamp, symbol, signal_type, confidence, entry_score,
             supertrend_5m_status, supertrend_15m_status, rsi_status,
             volume_status, pcr_status, vix_status, market_regime_status,
             price, rsi_value, pcr_value, vix_value, volume_ratio,
             signal_reason, blocking_conditions, action_taken, rejection_reason)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        params = (
            data.get('timestamp', datetime.now()),
            data.get('symbol'),
            data.get('signal_type'),
            data.get('confidence'),
            data.get('entry_score'),
            data.get('supertrend_5m_status'),
            data.get('supertrend_15m_status'),
            data.get('rsi_status'),
            data.get('volume_status'),
            data.get('pcr_status'),
            data.get('vix_status'),
            data.get('market_regime_status'),
            data.get('price'),
            data.get('rsi_value'),
            data.get('pcr_value'),
            data.get('vix_value'),
            data.get('volume_ratio'),
            data.get('signal_reason'),
            data.get('blocking_conditions'),
            data.get('action_taken'),
            data.get('rejection_reason')
        )
        
        return self.execute_query(query, params)
    
    def store_market_snapshot(self, data: Dict):
        """Store market analysis snapshot"""
        query = """
            INSERT INTO market_snapshots
            (timestamp, symbol, spot_price, futures_price, atm_strike,
             resistance_2, resistance_1, pivot_point, support_1, support_2,
             trend, trend_strength, market_regime, regime_reason)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        params = (
            data.get('timestamp', datetime.now()),
            data.get('symbol'),
            data.get('spot_price'),
            data.get('futures_price'),
            data.get('atm_strike'),
            data.get('resistance_2'),
            data.get('resistance_1'),
            data.get('pivot_point'),
            data.get('support_1'),
            data.get('support_2'),
            data.get('trend'),
            data.get('trend_strength'),
            data.get('market_regime'),
            data.get('regime_reason')
        )
        
        return self.execute_query(query, params)
    
    # ========================================================================
    # TRADE EXECUTION STORAGE
    # ========================================================================
    
    def store_trade_detailed(self, data: Dict):
        """Store detailed trade information"""
        query = """
            INSERT INTO trades_detailed
            (trade_date, entry_timestamp, exit_timestamp, symbol, instrument_token,
             trading_symbol, strike, option_type, expiry, side, strategy_direction,
             quantity, lot_size, entry_price, entry_reason, entry_signal_score,
             entry_conditions, exit_price, exit_reason, exit_conditions,
             initial_stop_loss, initial_target, trailing_sl, breakeven_triggered,
             max_profit, max_loss, gross_pnl, charges, net_pnl, pnl_percentage,
             entry_vix, entry_pcr, entry_trend, entry_rsi,
             exit_vix, exit_pcr, exit_trend, exit_rsi,
             hold_duration_minutes, status, is_paper, entry_order_id, exit_order_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        # Convert JSON fields
        entry_conditions = json.dumps(data.get('entry_conditions', {}))
        exit_conditions = json.dumps(data.get('exit_conditions', {}))
        
        params = (
            data.get('trade_date'),
            data.get('entry_timestamp'),
            data.get('exit_timestamp'),
            data.get('symbol'),
            data.get('instrument_token'),
            data.get('trading_symbol'),
            data.get('strike'),
            data.get('option_type'),
            data.get('expiry'),
            data.get('side'),
            data.get('strategy_direction'),
            data.get('quantity'),
            data.get('lot_size'),
            data.get('entry_price'),
            data.get('entry_reason'),
            data.get('entry_signal_score'),
            entry_conditions,
            data.get('exit_price'),
            data.get('exit_reason'),
            exit_conditions,
            data.get('initial_stop_loss'),
            data.get('initial_target'),
            data.get('trailing_sl'),
            data.get('breakeven_triggered', False),
            data.get('max_profit'),
            data.get('max_loss'),
            data.get('gross_pnl'),
            data.get('charges', 0),
            data.get('net_pnl'),
            data.get('pnl_percentage'),
            data.get('entry_vix'),
            data.get('entry_pcr'),
            data.get('entry_trend'),
            data.get('entry_rsi'),
            data.get('exit_vix'),
            data.get('exit_pcr'),
            data.get('exit_trend'),
            data.get('exit_rsi'),
            data.get('hold_duration_minutes'),
            data.get('status'),
            data.get('is_paper', True),
            data.get('entry_order_id'),
            data.get('exit_order_id')
        )
        
        return self.execute_query(query, params)
    
    def store_trade_event(self, trade_id: int, event_type: str, data: Dict):
        """Store trade lifecycle event"""
        query = """
            INSERT INTO trade_events
            (trade_id, timestamp, event_type, price, description, metadata)
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        
        metadata = json.dumps(data.get('metadata', {}))
        
        params = (
            trade_id,
            data.get('timestamp', datetime.now()),
            event_type,
            data.get('price'),
            data.get('description'),
            metadata
        )
        
        return self.execute_query(query, params)
    
    # ========================================================================
    # ANALYTICS & REPORTING
    # ========================================================================
    
    def get_daily_trades(self, trade_date: date) -> List[Dict]:
        """Get all trades for a specific date"""
        query = """
            SELECT * FROM trades_detailed
            WHERE trade_date = %s
            ORDER BY entry_timestamp DESC
        """
        
        return self.execute_query(query, (trade_date,), fetch=True) or []
    
    def get_trade_analysis(self, trade_date: date) -> Dict:
        """Get comprehensive trade analysis for a date"""
        query = """
            SELECT 
                COUNT(*) as total_trades,
                SUM(CASE WHEN net_pnl > 0 THEN 1 ELSE 0 END) as winning_trades,
                SUM(CASE WHEN net_pnl < 0 THEN 1 ELSE 0 END) as losing_trades,
                SUM(CASE WHEN net_pnl = 0 THEN 1 ELSE 0 END) as breakeven_trades,
                SUM(CASE WHEN net_pnl > 0 THEN net_pnl ELSE 0 END) as gross_profit,
                SUM(CASE WHEN net_pnl < 0 THEN ABS(net_pnl) ELSE 0 END) as gross_loss,
                SUM(net_pnl) as net_pnl,
                AVG(CASE WHEN net_pnl > 0 THEN net_pnl END) as avg_win,
                AVG(CASE WHEN net_pnl < 0 THEN net_pnl END) as avg_loss,
                MAX(net_pnl) as largest_win,
                MIN(net_pnl) as largest_loss,
                AVG(hold_duration_minutes) as avg_hold_time
            FROM trades_detailed
            WHERE trade_date = %s AND status = 'CLOSED'
        """
        
        results = self.execute_query(query, (trade_date,), fetch=True)
        return results[0] if results else {}
    
    def get_missed_opportunities(self, start_date: date, end_date: date) -> List[Dict]:
        """Get missed trading opportunities"""
        query = """
            SELECT * FROM missed_opportunities
            WHERE DATE(timestamp) BETWEEN %s AND %s
            ORDER BY timestamp DESC
        """
        
        return self.execute_query(query, (start_date, end_date), fetch=True) or []
    
    def get_signal_effectiveness(self, days: int = 7) -> List[Dict]:
        """Get signal effectiveness statistics"""
        query = """
            SELECT * FROM v_signal_effectiveness
            WHERE signal_date >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
            ORDER BY signal_date DESC
        """
        
        return self.execute_query(query, (days,), fetch=True) or []
    
    def close(self):
        """Close connection pool"""
        if self.pool:
            self.pool.close()
            logger.info("MySQL connection pool closed")


# Global MySQL service instance
mysql_service = None


def get_mysql_service(config: Dict = None) -> Optional[MySQLService]:
    """
    Get or create MySQL service instance
    
    Args:
        config: MySQL configuration dict with keys: host, port, database, user, password
        
    Returns:
        MySQLService instance or None
    """
    global mysql_service
    
    if mysql_service is None and config:
        try:
            mysql_service = MySQLService(**config)
        except Exception as e:
            logger.error(f"Failed to create MySQL service: {e}")
            return None
    
    return mysql_service
