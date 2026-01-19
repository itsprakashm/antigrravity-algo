"""
PCR Service Module
PHASE 2: PCR Health API (Using Angel One Official API)
PHASE 4: PCR Trade Permission Filter

Responsibility:
- Fetch PCR data from Angel One generic PCR Endpoint.
- Map generic symbols (NIFTY) to Futures Trading Symbols (NIFTY26JAN...FUT).
- Provide Market Bias.
- Check Trade Permissions based on PCR.
"""

import logging
import requests
from datetime import datetime
from typing import Dict, Optional, Tuple, List

logger = logging.getLogger(__name__)

class PCRService:
    def __init__(self, angel_auth, greeks_service=None):
        self.angel_auth = angel_auth
        self.greeks_service = greeks_service  # Kept for compatibility if needed
        
        # Official Angel One PCR Endpoint
        self.PCR_API_URL = "https://apiconnect.angelone.in/rest/secure/angelbroking/marketData/v1/putCallRatio"
        
        # Cache the entire API response (list of all PCRs)
        self.global_pcr_cache = {
            'data': None,
            'timestamp': None
        }
        self.CACHE_DURATION = 60  # seconds

    def _fetch_all_pcr_data(self) -> Optional[List[Dict]]:
        """
        Internal: Fetch PCR data for ALL instruments from Angel One.
        Uses caching to prevent hitting API for every symbol request in short duration.
        """
        # Check cache
        if self.global_pcr_cache['data'] and self.global_pcr_cache['timestamp']:
            age = (datetime.now() - self.global_pcr_cache['timestamp']).total_seconds()
            if age < self.CACHE_DURATION:
                return self.global_pcr_cache['data']

        try:
            smart_api = self.angel_auth.get_instance()
            if not hasattr(smart_api, 'access_token'):
                logger.error("Angel One not authenticated for PCR fetch")
                return None

            headers = {
                "Authorization": f"Bearer {smart_api.access_token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-UserType": "USER",
                "X-SourceID": "WEB",
                "X-ClientLocalIP": "127.0.0.1",
                "X-ClientPublicIP": "127.0.0.1",
                "X-MACAddress": "00:00:00:00:00:00",
                "X-PrivateKey": self.angel_auth.api_key
            }

            # GET request (No body)
            response = requests.get(self.PCR_API_URL, headers=headers, timeout=10)

            if response.status_code != 200:
                logger.error(f"PCR API HTTP Error {response.status_code}: {response.text}")
                return None

            data = response.json()
            
            if not data.get('status'):
                logger.error(f"PCR API returned false status: {data.get('message')}")
                return None
                
            pcr_list = data.get('data', [])
            
            # Update Cache
            self.global_pcr_cache = {
                'data': pcr_list,
                'timestamp': datetime.now()
            }
            logger.info(f"Refreshed PCR cache with {len(pcr_list)} instruments")
            
            return pcr_list

        except Exception as e:
            logger.error(f"Exception fetching PCR data: {e}")
            return None

    def get_pcr(self, symbol: str) -> Dict:
        """
        Fetch PCR for the given symbol (NIFTY/BANKNIFTY).
        Maps generic symbol to the corresponding Futures instrument in the API response.
        
        Returns:
            {
                "status": "OK" | "ERROR",
                "pcr": float,
                "bias": "BULLISH" | "BEARISH" | "NEUTRAL",
                "trading_symbol": str,
                "timestamp": str
            }
        """
        try:
            # 1. Fetch all data
            pcr_list = self._fetch_all_pcr_data()
            if not pcr_list:
                return {"status": "ERROR", "error": "Failed to fetch PCR data from API"}

            # 2. Find matching symbol
            # API returns generic list like [{"pcr": 1.04, "tradingSymbol": "NIFTY25JAN24FUT"}, ...]
            # We need to match "NIFTY" to "NIFTY...FUT" and "BANKNIFTY" to "BANKNIFTY...FUT"
            
            target_prefix = symbol.upper()
            
            # Regex logic without regex lib overhead:
            # Look for item where tradingSymbol STARTS with target_prefix
            # AND the character immediately following prefix is a digit (Start of date).
            # This distinguishes NIFTY from NIFTYIT.
            
            candidates = []
            
            for item in pcr_list:
                tsym = item.get('tradingSymbol', '')
                
                if tsym.startswith(target_prefix):
                    remainder = tsym[len(target_prefix):]
                    if len(remainder) > 0 and remainder[0].isdigit() and tsym.endswith('FUT'):
                        candidates.append(item)

            if not candidates:
                 logger.warning(f"No PCR candidates found for symbol {symbol}")
                 return {"status": "ERROR", "error": f"No PCR data found for symbol {symbol}"}

            # 3. Select Best Candidate
            # Default to first found
            found_item = candidates[0]
            
            # IMPROVEMENT: Search for a candidate with non-zero PCR.
            # Often far-month expiries have 0 volume/PCR.
            valid_candidates = [c for c in candidates if float(c.get('pcr', 0)) > 0]
            
            if valid_candidates:
                found_item = valid_candidates[0]
                logger.info(f"Selected valid PCR candidate for {symbol}: {found_item.get('tradingSymbol')} (PCR: {found_item.get('pcr')})")
            else:
                logger.warning(f"All PCR candidates for {symbol} have 0.0 value. Using default: {found_item.get('tradingSymbol')}")
            
            pcr_val = float(found_item.get('pcr', 0))
            tsym = found_item.get('tradingSymbol')
            
            # 4. Determine Bias
            bias = "NEUTRAL"
            if pcr_val > 1.05:
                bias = "BULLISH"
            elif pcr_val < 0.95:
                bias = "BEARISH"

            return {
                "status": "OK",
                "symbol": symbol,
                "trading_symbol": tsym,
                "pcr": pcr_val,
                "bias": bias,
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"PCR Extraction Error: {e}")
            return {"status": "ERROR", "error": str(e)}

    def check_trade_permission(self, symbol: str, side: str) -> Tuple[bool, str]:
        """
        Phase 4: Permission Filter
        BUY blocked if PCR > 1.3
        SELL blocked if PCR < 0.7
        
        Returns: (Allowed: bool, Reason: str)
        """
        pcr_data = self.get_pcr(symbol)
        
        if pcr_data['status'] != 'OK':
            # Fail-safe: If API fails, we ALLOW trading
            return True, "PCR_UNAVAILABLE_SKIP_CHECK"
            
        pcr = pcr_data['pcr']
        
        if side == 'BUY' and pcr > 1.3:
            return False, f"PCR Permission Denied: BUY blocked (PCR {pcr} > 1.3)"
            
        if side == 'SELL' and pcr < 0.7:
             return False, f"PCR Permission Denied: SELL blocked (PCR {pcr} < 0.7)"
             
        return True, "OK"
