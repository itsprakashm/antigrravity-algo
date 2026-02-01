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
from rate_limiter import get_market_data_api

logger = logging.getLogger(__name__)

class PCRService:
    def __init__(self, angel_auth, greeks_service=None):
        self.angel_auth = angel_auth
        self.greeks_service = greeks_service  # Kept for compatibility if needed
        
        # Rate Limited API
        self.api_wrapper = get_market_data_api()
        
        # Official Angel One PCR Endpoint
        self.PCR_API_URL = "https://apiconnect.angelone.in/rest/secure/angelbroking/marketData/v1/putCallRatio"
        
        # Cache the entire API response (list of all PCRs)
        self.global_pcr_cache = {
            'data': None,
            'timestamp': None
        }
        self.CACHE_DURATION = 300  # Increased to 5 minutes to reduce API hitting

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
            
            # Define the actual API call logic
            def _execute_api_call():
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
                # We use raw requests but wrapped in rate limiter
                response = requests.get(self.PCR_API_URL, headers=headers, timeout=10)

                if response.status_code != 200:
                    if response.status_code in [403, 429]:
                        raise Exception(f"Rate limit exceeded (HTTP {response.status_code})")
                    else:
                        raise Exception(f"PCR API HTTP Error {response.status_code}: {response.text}")

                data = response.json()
                
                if not data.get('status'):
                    logger.error(f"PCR API returned false status: {data.get('message')}")
                    return None
                    
                return data.get('data', [])

            # Execute with Rate Limiter
            # use_cache=False because we handle our own caching above
            pcr_list = self.api_wrapper.call(_execute_api_call, use_cache=False)
            
            if pcr_list:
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
            found_item = None
            
            logger.info(f"🔍 Searching PCR for {target_prefix} in {len(pcr_list)} items")
            
            candidates = []
            
            for item in pcr_list:
                tsym = item.get('tradingSymbol', '')
                
                # Loose matching: Starts with SYMBOL, contains digit, ends with FUT
                # Example: NIFTY29JAN26FUT starts with NIFTY
                if tsym.startswith(target_prefix):
                    remainder = tsym[len(target_prefix):] # e.g. 29JAN26FUT
                    if len(remainder) > 0 and remainder[0].isdigit() and tsym.endswith('FUT'):
                        candidates.append(item)

            if not candidates:
                 logger.warning(f"❌ No PCR candidates found for {target_prefix}. Sample items: {[x.get('tradingSymbol') for x in pcr_list[:5]]}")
                 return {"status": "ERROR", "error": f"No PCR data found for symbol {symbol}"}
            
            # Sort candidates by symbol to pick nearest expiry usually?
            # Or assume random order.
            found_item = candidates[0]
            logger.info(f"✅ Found PCR Candidate: {found_item.get('tradingSymbol')} = {found_item.get('pcr')}")
            
            pcr_val = float(found_item.get('pcr', 0))
            tsym = found_item.get('tradingSymbol')
            
            # 3. Determine Bias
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
