"""
Correlation Analysis Module
Analyzes correlation between NIFTY and BANKNIFTY to prevent over-exposure
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class CorrelationAnalyzer:
    def __init__(self):
        self.correlation_window = 20  # 20 candles for rolling correlation
        self.high_correlation_threshold = 0.85  # Block if correlation > 85%
        self.correlation_cache = {}
        self.cache_ttl = 300  # 5 minutes
        
    def calculate_correlation(self, df_nifty, df_banknifty):
        """
        Calculate rolling correlation between NIFTY and BANKNIFTY
        
        Args:
            df_nifty: DataFrame with NIFTY price data
            df_banknifty: DataFrame with BANKNIFTY price data
            
        Returns:
            float: Current correlation coefficient (-1 to 1)
        """
        try:
            # Ensure both dataframes have same length
            min_len = min(len(df_nifty), len(df_banknifty))
            
            if min_len < self.correlation_window:
                logger.warning(f"Insufficient data for correlation: {min_len} < {self.correlation_window}")
                return 0.0
            
            # Get last N candles
            nifty_prices = df_nifty['close'].tail(self.correlation_window)
            banknifty_prices = df_banknifty['close'].tail(self.correlation_window)
            
            # Calculate correlation
            correlation = nifty_prices.corr(banknifty_prices)
            
            if pd.isna(correlation):
                return 0.0
                
            return float(correlation)
            
        except Exception as e:
            logger.error(f"Correlation calculation error: {e}")
            return 0.0
    
    def check_correlation_risk(self, symbol, df_nifty, df_banknifty, open_trades):
        """
        Check if correlation-based risk limits are exceeded
        
        Args:
            symbol: Current symbol being traded
            df_nifty: NIFTY price data
            df_banknifty: BANKNIFTY price data
            open_trades: List of currently open trades
            
        Returns:
            tuple: (can_trade: bool, reason: str, correlation: float)
        """
        try:
            # Calculate current correlation
            correlation = self.calculate_correlation(df_nifty, df_banknifty)
            
            # Check if we already have an open trade in the other instrument
            other_symbol = 'BANKNIFTY' if symbol == 'NIFTY' else 'NIFTY'
            
            has_other_trade = any(
                trade.symbol == other_symbol and trade.status == 'OPEN' 
                for trade in open_trades
            )
            
            # If high correlation and already have position in other instrument
            if correlation > self.high_correlation_threshold and has_other_trade:
                reason = (f"High correlation ({correlation:.2f}) with {other_symbol}. "
                         f"Already have open position in {other_symbol}. "
                         f"Blocking to prevent over-exposure.")
                return False, reason, correlation
            
            # Check for divergence opportunity (low/negative correlation)
            if correlation < 0.3 and has_other_trade:
                reason = (f"Low correlation ({correlation:.2f}) - Divergence detected. "
                         f"This could be a good opportunity.")
                return True, reason, correlation
            
            # Normal case
            reason = f"Correlation: {correlation:.2f} - Within acceptable range"
            return True, reason, correlation
            
        except Exception as e:
            logger.error(f"Correlation risk check error: {e}")
            return True, "Correlation check failed, allowing trade", 0.0
    
    def get_correlation_adjusted_position_size(self, base_quantity, correlation):
        """
        Adjust position size based on correlation
        High correlation = reduce size to manage risk
        
        Args:
            base_quantity: Base position size
            correlation: Current correlation coefficient
            
        Returns:
            int: Adjusted position size
        """
        try:
            # If correlation > 0.85, reduce position by 30%
            if correlation > 0.85:
                return int(base_quantity * 0.7)
            
            # If correlation > 0.70, reduce position by 15%
            elif correlation > 0.70:
                return int(base_quantity * 0.85)
            
            # Normal position size
            return base_quantity
            
        except Exception as e:
            logger.error(f"Position size adjustment error: {e}")
            return base_quantity
    
    def get_correlation_status(self, correlation):
        """
        Get human-readable correlation status
        
        Args:
            correlation: Correlation coefficient
            
        Returns:
            dict: Status information
        """
        if correlation > 0.85:
            return {
                'level': 'VERY_HIGH',
                'color': 'red',
                'message': 'Strong positive correlation - High risk of simultaneous loss',
                'action': 'REDUCE_EXPOSURE'
            }
        elif correlation > 0.70:
            return {
                'level': 'HIGH',
                'color': 'orange',
                'message': 'High correlation - Consider reducing position size',
                'action': 'REDUCE_SIZE'
            }
        elif correlation > 0.50:
            return {
                'level': 'MODERATE',
                'color': 'yellow',
                'message': 'Moderate correlation - Normal risk',
                'action': 'NORMAL'
            }
        elif correlation > 0.30:
            return {
                'level': 'LOW',
                'color': 'green',
                'message': 'Low correlation - Good diversification',
                'action': 'NORMAL'
            }
        else:
            return {
                'level': 'VERY_LOW',
                'color': 'blue',
                'message': 'Very low/negative correlation - Divergence opportunity',
                'action': 'OPPORTUNITY'
            }
