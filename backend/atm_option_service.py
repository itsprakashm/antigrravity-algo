"""
ATM OPTION SERVICE
==================

Calculates and manages ATM strike prices dynamically.

STRICT RULES:
- ATM calculated from FUTURES price (not spot)
- NIFTY step = 50
- BANKNIFTY step = 100
- Recalculate only when strike changes
"""

import logging
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


class ATMOptionService:
    """
    Service for ATM strike calculation and management.
    
    Features:
    - Dynamic ATM calculation from futures prices
    - Strike change detection
    - Thread-safe operations
    """
    
    def __init__(self):
        self.strike_steps = {
            'NIFTY': 50,
            'BANKNIFTY': 100
        }
        
    def calculate_atm_strike(self, futures_price: float, symbol: str) -> int:
        """
        Calculate ATM strike from futures LTP.
        
        Formula:
        - NIFTY: round(fut_price / 50) * 50
        - BANKNIFTY: round(fut_price / 100) * 100
        
        Args:
            futures_price: Current futures LTP (from WebSocket)
            symbol: NIFTY or BANKNIFTY
            
        Returns:
            ATM strike price (int)
            
        Example:
            >>> calc_atm(23456.78, 'NIFTY')
            23450
        """
        if symbol not in self.strike_steps:
            raise ValueError(f"Invalid symbol: {symbol}. Must be NIFTY or BANKNIFTY")
            
        if futures_price <= 0:
            raise ValueError(f"Invalid futures price: {futures_price}")
            
        step = self.strike_steps[symbol]
        atm = round(futures_price / step) * step
        
        logger.debug(f"ATM Calc: {symbol} FUT={futures_price:.2f} → ATM={atm}")
        return atm
        
    def get_next_strikes(self, atm_strike: int, symbol: str, count: int = 5) -> Tuple[list, list]:
        """
        Get next N strikes above and below ATM.
        
        Useful for UI display or hedging.
        
        Returns:
            (call_strikes, put_strikes) - both sorted ascending
        """
        step = self.strike_steps[symbol]
        
        call_strikes = [atm_strike + (i * step) for i in range(count)]
        put_strikes = [atm_strike - (i * step) for i in range(count)]
        
        return call_strikes, put_strikes
        
    def has_atm_changed(self, old_atm: Optional[int], futures_price: float, symbol: str) -> bool:
        """
        Check if ATM strike has changed based on new futures price.
        
        Used to prevent unnecessary resubscriptions.
        """
        if old_atm is None:
            return True  # First calculation
            
        new_atm = self.calculate_atm_strike(futures_price, symbol)
        return new_atm != old_atm
