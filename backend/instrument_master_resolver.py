"""
INSTRUMENT MASTER RESOLVER
===========================

Resolves instrument tokens from the downloaded Instruments master file.

STRICT RULES:
- ALL tokens must come from Instruments file
- NO hardcoded tokens
- Thread-safe token lookups
- Efficient in-memory indexing
"""

import logging
from datetime import datetime, date
from typing import Optional
from models import db, InstrumentMaster

logger = logging.getLogger(__name__)


class InstrumentMasterResolver:
    """
    Resolves instrument tokens from database (Instruments master).
    
    Features:
    - Fast token lookup by symbol/strike/expiry
    - Caching for performance
    - Automatic expiry selection
    """
    
    def __init__(self, app):
        self.app = app
        self._token_cache = {}  # Cache for frequently used tokens
        
    def get_futures_token(self, symbol: str) -> Optional[str]:
        """
        Get current month futures contract token.
        
        Args:
            symbol: NIFTY or BANKNIFTY
            
        Returns:
            Token string or None
        """
        cache_key = f"FUT_{symbol}"
        if cache_key in self._token_cache:
            return self._token_cache[cache_key]
            
        try:
            with self.app.app_context():
                today = date.today()
                
                instrument = InstrumentMaster.query.filter(
                    InstrumentMaster.symbol == symbol,
                    InstrumentMaster.instrument_type == 'FUT',
                    InstrumentMaster.expiry >= today
                ).order_by(InstrumentMaster.expiry).first()
                
                if instrument:
                    token = str(instrument.token)
                    self._token_cache[cache_key] = token
                    logger.info(f"🔍 Resolved {symbol} Futures: Token={token}, Expiry={instrument.expiry}")
                    return token
                else:
                    logger.error(f"❌ No Futures contract found for {symbol}")
                    return None
                    
        except Exception as e:
            logger.error(f"❌ Futures token resolution failed: {e}")
            return None
            
    def get_option_token(self, symbol: str, expiry: date, strike: int, option_type: str) -> Optional[str]:
        """
        Get option contract token.
        
        Args:
            symbol: NIFTY or BANKNIFTY
            expiry: Expiry date
            strike: Strike price (int)
            option_type: 'CE' or 'PE'
            
        Returns:
            Token string or None
        """
        cache_key = f"OPT_{symbol}_{expiry}_{strike}_{option_type}"
        if cache_key in self._token_cache:
            return self._token_cache[cache_key]
            
        try:
            with self.app.app_context():
                # Allow minor tolerance for strike float matching
                tolerance = 0.5
                instrument = InstrumentMaster.query.filter(
                    InstrumentMaster.symbol == symbol,
                    InstrumentMaster.instrument_type == option_type,
                    InstrumentMaster.expiry == expiry,
                    InstrumentMaster.strike >= strike - tolerance,
                    InstrumentMaster.strike <= strike + tolerance
                ).first()
                
                if instrument:
                    token = str(instrument.token)
                    self._token_cache[cache_key] = token
                    logger.debug(f"🔍 Resolved {symbol} {strike} {option_type}: Token={token}")
                    return token
                else:
                    logger.warning(f"⚠️ Option not found: {symbol} {strike} {option_type} exp={expiry}")
                    return None
                    
        except Exception as e:
            logger.error(f"❌ Option token resolution failed: {e}")
            return None
            
    def get_current_expiry(self, symbol: str) -> Optional[date]:
        """
        Get current week expiry date for options.
        
        Returns:
            Date object or None
        """
        try:
            with self.app.app_context():
                today = date.today()
                
                expiry_row = db.session.query(InstrumentMaster.expiry).filter(
                    InstrumentMaster.symbol == symbol,
                    InstrumentMaster.instrument_type.in_(['CE', 'PE']),
                    InstrumentMaster.expiry >= today
                ).order_by(InstrumentMaster.expiry).distinct().first()
                
                return expiry_row[0] if expiry_row else None
                
        except Exception as e:
            logger.error(f"❌ Expiry resolution failed: {e}")
            return None
            
    def get_trading_symbol_from_token(self, token: str) -> Optional[str]:
        """
        Reverse lookup: Get trading symbol from token.
        """
        try:
            with self.app.app_context():
                instrument = InstrumentMaster.query.filter(
                    InstrumentMaster.token == token  # token is stored as String in Model
                ).first()
                
                return instrument.name if instrument else None
                
        except Exception as e:
            logger.error(f"❌ Symbol lookup failed: {e}")
            return None
            
    def clear_cache(self):
        """Clear token cache (call after Instrument master update)"""
        self._token_cache.clear()
        logger.info("🗑️ Instrument token cache cleared")
