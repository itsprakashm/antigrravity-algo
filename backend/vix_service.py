"""
VIX Service Module
==================

Responsibility:
- Fetch India VIX from Angel One WebSocket or REST API
- Classify volatility regime
- Adjust position sizing based on VIX
- Block/Allow trades based on volatility conditions
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Tuple

logger = logging.getLogger(__name__)

class VIXService:
    """
    India VIX Service for Volatility-Based Risk Management
    
    VIX Interpretation:
    - VIX < 12: Very Low Volatility (Complacency)
    - VIX 12-20: Low to Normal Volatility
    - VIX 20-30: Elevated Volatility
    - VIX > 30: High Volatility (Fear/Panic)
    """
    
    # India VIX Token for Angel One
    INDIA_VIX_TOKEN = "26017"  # NSE CM
    
    def __init__(self, ws_price_service=None, angel_auth=None):
        """
        Initialize VIX Service
        
        Args:
            ws_price_service: WebSocket service to fetch real-time VIX
            angel_auth: Angel One auth (for REST API fallback)
        """
        self.ws_price_service = ws_price_service
        self.angel_auth = angel_auth
        
        # VIX Cache
        self.vix_cache = {
            'value': None,
            'regime': 'UNKNOWN',
            'timestamp': None
        }
        
        self.cache_ttl = 300  # 5 minutes (VIX doesn't change rapidly)
        
        # Subscribe to VIX via WebSocket if available
        # NOTE: Do NOT auto-subscribe here. Wait for WebSocket connection.
        # subscription will be handled by app.py or ws_price_service after login
        pass
    
    def subscribe_to_vix(self):
        """Subscribe to India VIX via WebSocket - Call after login"""
        if self.ws_price_service:
            self._subscribe_to_vix()
        """Subscribe to India VIX via WebSocket"""
        try:
            # India VIX is on NSE CM (Exchange Type 1)
            # Add to WebSocket subscriptions
            logger.info(f"📊 Subscribing to India VIX (Token: {self.INDIA_VIX_TOKEN})")
            
            # Direct subscription call
            self.ws_price_service._subscribe_tokens([self.INDIA_VIX_TOKEN], exchange_type=1)
            logger.info("✅ India VIX subscription successful")
            
        except Exception as e:
            logger.error(f"❌ Failed to subscribe to India VIX: {e}")
    
    def get_vix(self) -> Dict:
        """
        Get current India VIX value
        
        Returns:
            {
                'status': 'OK' | 'ERROR',
                'vix': float,
                'regime': 'VERY_LOW' | 'LOW' | 'NORMAL' | 'ELEVATED' | 'HIGH',
                'timestamp': str,
                'source': 'WEBSOCKET' | 'CACHE' | 'API'
            }
        """
        try:
            # 1. Try WebSocket (Real-time)
            if self.ws_price_service:
                vix_price = self.ws_price_service.get_price(self.INDIA_VIX_TOKEN, max_age_seconds=60)
                
                if vix_price is not None:
                    regime = self._classify_vix_regime(vix_price)
                    
                    # Update cache
                    self.vix_cache = {
                        'value': vix_price,
                        'regime': regime,
                        'timestamp': datetime.now()
                    }
                    
                    return {
                        'status': 'OK',
                        'vix': vix_price,
                        'regime': regime,
                        'timestamp': datetime.now().isoformat(),
                        'source': 'WEBSOCKET'
                    }
            
            # 2. Try Cache (if fresh)
            if self.vix_cache['value'] is not None and self.vix_cache['timestamp']:
                age = (datetime.now() - self.vix_cache['timestamp']).total_seconds()
                if age < self.cache_ttl:
                    return {
                        'status': 'OK',
                        'vix': self.vix_cache['value'],
                        'regime': self.vix_cache['regime'],
                        'timestamp': self.vix_cache['timestamp'].isoformat(),
                        'source': 'CACHE'
                    }
            
            # 3. Try REST API (Fallback for Weekends/Market Closed)
            api_data = self._fetch_from_api()
            if api_data:
                return api_data

            # 4. Fallback: No data available
            logger.warning("⚠️ India VIX data unavailable")
            return {'status': 'ERROR', 'error': 'VIX data unavailable'}
            
        except Exception as e:
            logger.error(f"❌ VIX Fetch Error: {e}")
            return {'status': 'ERROR', 'error': str(e)}

    def _fetch_from_api(self):
        """Fetch VIX from REST API (Fallback)"""
        try:
            if not self.angel_auth:
                return None
                
            # Fetch LTP from NSE CM
            # Note: "INDIA VIX" symbol name might vary, but token "26017" is standard for NSE data.
            # Using ltpData requires correct trading symbol.
            # We try standard Known Symbols.
            
            # Try fetching by Token (if API supports it in newer versions, or use Search)
            # Standard smartAPI ltpData takes: exchange, tradingsymbol, symboltoken
            
            # We will use the VIX token "26017" which we know.
            # Trading Symbol for VIX is usually "INDIA VIX"
            
            resp = self.angel_auth.get_instance().ltpData("NSE", "INDIA VIX", self.INDIA_VIX_TOKEN)
            
            if resp and resp.get('status') and resp.get('data'):
                vix_value = float(resp['data']['ltp'])
                regime = self._classify_vix_regime(vix_value)
                
                # Update Cache
                self.vix_cache = {
                    'value': vix_value,
                    'regime': regime,
                    'timestamp': datetime.now()
                }
                
                return {
                    'status': 'OK',
                    'vix': vix_value,
                    'regime': regime,
                    'timestamp': datetime.now().isoformat(),
                    'source': 'API_FALLBACK'
                }
        except Exception as e:
            logger.debug(f"VIX API Fallback failed: {e}")
            return None

    def _classify_vix_regime(self, vix: float) -> str:
        """
        Classify current volatility regime
        
        Args:
            vix: India VIX value
            
        Returns:
            Regime classification
        """
        if vix < 12:
            return 'VERY_LOW'
        elif vix < 20:
            return 'LOW'
        elif vix < 25:
            return 'NORMAL'
        elif vix < 35:
            return 'ELEVATED'
        else:
            return 'HIGH'
    
    def get_position_size_multiplier(self, vix: float) -> float:
        """
        Calculate position size adjustment based on VIX
        
        Logic:
        - VIX < 12: 1.2x (Low volatility, increase size)
        - VIX 12-20: 1.0x (Normal)
        - VIX 20-30: 0.7x (Elevated, reduce size)
        - VIX > 30: 0.5x (High volatility, minimal size)
        
        Args:
            vix: India VIX value
            
        Returns:
            Multiplier (0.5 to 1.2)
        """
        if vix < 12:
            return 1.2
        elif vix < 20:
            return 1.0
        elif vix < 30:
            return 0.7
        else:
            return 0.5
    
    def check_trade_permission(self, vix_threshold: float = 40.0) -> Tuple[bool, str]:
        """
        Check if trading is allowed based on VIX
        
        Args:
            vix_threshold: Maximum VIX to allow trading (default: 40)
            
        Returns:
            (allowed: bool, reason: str)
        """
        vix_data = self.get_vix()
        
        if vix_data['status'] != 'OK':
            # Fail-safe: Allow trading if VIX unavailable
            return True, "VIX_UNAVAILABLE_SKIP_CHECK"
        
        vix = vix_data['vix']
        regime = vix_data['regime']
        
        # Block trading if VIX too high
        if vix > vix_threshold:
            return False, f"VIX_TOO_HIGH: {vix:.2f} > {vix_threshold} (Regime: {regime})"
        
        return True, f"OK (VIX: {vix:.2f}, Regime: {regime})"
    
    def get_sl_target_adjustment(self, vix: float) -> Dict[str, float]:
        """
        Suggest SL/Target adjustments based on VIX
        
        Logic:
        - High VIX: Wider SL (more noise), wider targets
        - Low VIX: Tighter SL (less noise), standard targets
        
        Args:
            vix: India VIX value
            
        Returns:
            {
                'sl_multiplier': float,  # Multiply standard SL by this
                'target_multiplier': float  # Multiply standard target by this
            }
        """
        if vix < 15:
            # Low volatility: Tight stops, standard targets
            return {
                'sl_multiplier': 0.8,
                'target_multiplier': 1.0
            }
        elif vix < 25:
            # Normal volatility: Standard
            return {
                'sl_multiplier': 1.0,
                'target_multiplier': 1.0
            }
        elif vix < 35:
            # Elevated volatility: Wider stops, wider targets
            return {
                'sl_multiplier': 1.3,
                'target_multiplier': 1.2
            }
        else:
            # High volatility: Much wider stops
            return {
                'sl_multiplier': 1.5,
                'target_multiplier': 1.5
            }
    
    def get_vix_summary(self) -> Dict:
        """
        Get comprehensive VIX summary for dashboard/analytics
        
        Returns:
            Detailed VIX information
        """
        vix_data = self.get_vix()
        
        if vix_data['status'] != 'OK':
            return vix_data
        
        vix = vix_data['vix']
        regime = vix_data['regime']
        
        # Calculate adjustments
        pos_size_mult = self.get_position_size_multiplier(vix)
        sl_target_adj = self.get_sl_target_adjustment(vix)
        trade_allowed, trade_msg = self.check_trade_permission()
        
        # Generate recommendations
        if regime == 'VERY_LOW':
            recommendation = "⚠️ VIX très bas - Watch for volatility spike"
        elif regime == 'LOW':
            recommendation = "✅ Normal trading conditions"
        elif regime == 'NORMAL':
            recommendation = "✅ Stable volatility - Ideal for trading"
        elif regime == 'ELEVATED':
            recommendation = "⚠️ Reduced position sizes recommended"
        else:
            recommendation = "🚫 Consider halting trades - Extreme volatility"
        
        return {
            'status': 'OK',
            'vix': vix,
            'regime': regime,
            'position_size_multiplier': pos_size_mult,
            'sl_multiplier': sl_target_adj['sl_multiplier'],
            'target_multiplier': sl_target_adj['target_multiplier'],
            'trade_allowed': trade_allowed,
            'trade_reason': trade_msg,
            'recommendation': recommendation,
            'timestamp': vix_data['timestamp'],
            'source': vix_data['source']
        }
