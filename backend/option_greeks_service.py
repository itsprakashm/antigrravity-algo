"""
Option Greeks Service Module
PHASE 1: Health Check & Validation
PHASE 2: Strike Selection using Greeks

This module is ONLY for strike selection after direction is determined
by existing entry logic (Supertrend + RSI + Volume).

Greeks NEVER determine trade direction.
"""

import logging
import requests
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Tuple

logger = logging.getLogger(__name__)

class OptionGreeksService:
    """
    Handles Option Greeks fetching, validation, and strike selection.
    Does NOT interfere with entry/exit signal logic.
    """
    
    def __init__(self, angel_auth):
        self.angel_auth = angel_auth
        self.greeks_cache = {}  # Cache by (underlying, expiry) -> data
        self.cache_timestamp = {}
        self.CACHE_DURATION_SECONDS = 60  # 1 minute cache per expiry
        
        # Angel One API Endpoint
        self.GREEKS_API_URL = "https://apiconnect.angelone.in/rest/secure/angelbroking/marketData/v1/optionGreek"
        
        # PHASE 2: Greek Filter Criteria (STRICT - DO NOT MODIFY)
        self.GREEK_FILTERS = {
            'CE': {
                'delta_min': 0.45,
                'delta_max': 0.60,
                'delta_target': 0.55  # Prefer closest to this
            },
            'PE': {
                'delta_min': -0.60,
                'delta_max': -0.45,
                'delta_target': -0.55  # Prefer closest to this
            },
            'gamma_min': 0.0015,
            'theta_max_abs': 6,
            'iv_max': 30,
            'volume_min': 10000
        }
    
    def validate_greeks_health(self, underlying: str, expiry_date: str) -> Dict:
        """
        PHASE 1: Health Check Endpoint Logic
        
        Validates if Option Greek data from Angel One is:
        - Available
        - Non-empty
        - Numerically valid
        - Stable across strikes
        
        Args:
            underlying: "NIFTY" or "BANKNIFTY"
            expiry_date: Format "25JAN2024"
            
        Returns:
            {
                "status": "OK" | "ERROR",
                "underlying": str,
                "expiry": str,
                "summary": {
                    "total_strikes": int,
                    "ce_count": int,
                    "pe_count": int,
                    "delta_range": [min, max],
                    "iv_range": [min, max],
                    "timestamp": str
                },
                "error": str (if status == ERROR)
            }
        """
        try:
            # Fetch Greeks from API
            greeks_data = self._fetch_option_greeks(underlying, expiry_date)
            
            if not greeks_data:
                return {
                    "status": "ERROR",
                    "underlying": underlying,
                    "expiry": expiry_date,
                    "error": "No data returned from Angel One API"
                }
            
            # Validate data structure
            if 'data' not in greeks_data or not isinstance(greeks_data['data'], list):
                return {
                    "status": "ERROR",
                    "underlying": underlying,
                    "expiry": expiry_date,
                    "error": "Invalid data structure from API"
                }
            
            options = greeks_data['data']
            
            if len(options) == 0:
                return {
                    "status": "ERROR",
                    "underlying": underlying,
                    "expiry": expiry_date,
                    "error": "Empty options chain"
                }
            
            # Count CE/PE
            ce_count = sum(1 for opt in options if opt.get('optionType') == 'CE')
            pe_count = sum(1 for opt in options if opt.get('optionType') == 'PE')
            
            if ce_count == 0 or pe_count == 0:
                return {
                    "status": "ERROR",
                    "underlying": underlying,
                    "expiry": expiry_date,
                    "error": f"Missing option types (CE: {ce_count}, PE: {pe_count})"
                }
            
            # Validate numeric fields
            deltas = []
            ivs = []
            
            for opt in options:
                # Check required fields exist and are numeric
                required_fields = ['delta', 'gamma', 'theta', 'impliedVolatility']
                for field in required_fields:
                    if field not in opt:
                        return {
                            "status": "ERROR",
                            "underlying": underlying,
                            "expiry": expiry_date,
                            "error": f"Missing field '{field}' in option data"
                        }
                    
                    val = opt[field]
                    if val is None or (isinstance(val, str) and val.strip() == ''):
                        return {
                            "status": "ERROR",
                            "underlying": underlying,
                            "expiry": expiry_date,
                            "error": f"Null/empty value for field '{field}'"
                        }
                    
                    try:
                        float(val)
                    except (ValueError, TypeError):
                        return {
                            "status": "ERROR",
                            "underlying": underlying,
                            "expiry": expiry_date,
                            "error": f"Non-numeric value for field '{field}': {val}"
                        }
                
                # Collect stats
                deltas.append(float(opt['delta']))
                ivs.append(float(opt['impliedVolatility']))
            
            # Generate summary
            summary = {
                "total_strikes": len(options),
                "ce_count": ce_count,
                "pe_count": pe_count,
                "delta_range": [round(min(deltas), 4), round(max(deltas), 4)],
                "iv_range": [round(min(ivs), 2), round(max(ivs), 2)],
                "timestamp": datetime.now().isoformat()
            }
            
            logger.info(f"Greeks Health Check PASSED for {underlying} {expiry_date}: {summary}")
            
            return {
                "status": "OK",
                "underlying": underlying,
                "expiry": expiry_date,
                "summary": summary
            }
            
        except Exception as e:
            logger.error(f"Greeks Health Check Exception: {e}")
            return {
                "status": "ERROR",
                "underlying": underlying,
                "expiry": expiry_date,
                "error": f"Exception: {str(e)}"
            }
    
    def _fetch_option_greeks(self, underlying: str, expiry_date: str) -> Optional[Dict]:
        """
        Internal: Fetch option greeks from Angel One API with caching
        
        Args:
            underlying: "NIFTY" or "BANKNIFTY"
            expiry_date: Format "25JAN2024"
            
        Returns:
            API response dict or None on failure
        """
        cache_key = (underlying, expiry_date)
        
        # Check cache
        if cache_key in self.greeks_cache:
            cache_age = (datetime.now() - self.cache_timestamp[cache_key]).total_seconds()
            if cache_age < self.CACHE_DURATION_SECONDS:
                logger.debug(f"Using cached Greeks for {underlying} {expiry_date}")
                return self.greeks_cache[cache_key]
        
        # Fetch from API
        try:
            smart_api = self.angel_auth.get_instance()
            
            # Get auth token
            if not hasattr(smart_api, 'access_token') or not smart_api.access_token:
                logger.error("Angel One not authenticated")
                return None
            
            # Prepare request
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
            
            payload = {
                "name": underlying,
                "expirydate": expiry_date
            }
            
            logger.info(f"Fetching Option Greeks for {underlying} {expiry_date}")
            
            response = requests.post(
                self.GREEKS_API_URL,
                json=payload,
                headers=headers,
                timeout=10
            )
            
            if response.status_code != 200:
                logger.error(f"Greek API HTTP Error {response.status_code}: {response.text}")
                return None
            
            data = response.json()
            
            if not data.get('status'):
                logger.error(f"Greek API returned false status: {data.get('message')}")
                return None
            
            # Cache successful response
            self.greeks_cache[cache_key] = data
            self.cache_timestamp[cache_key] = datetime.now()
            
            logger.info(f"Successfully fetched {len(data.get('data', []))} option greeks")
            return data
            
        except Exception as e:
            logger.error(f"Exception fetching Greeks: {e}")
            return None
    
    def select_best_option(self, signal: str, underlying: str, expiry_date: str, 
                          spot_price: float) -> Optional[Dict]:
        """
        PHASE 2: Select best option strike based on Greek filters
        
        THIS DOES NOT GENERATE SIGNALS.
        Signal must come from existing strategy (Supertrend + RSI + Volume).
        
        Args:
            signal: "BUY" or "SELL" (from existing strategy)
            underlying: "NIFTY" or "BANKNIFTY"
            expiry_date: Format "25JAN2024"
            spot_price: Current spot price
            
        Returns:
            {
                "strike": 21000,
                "option_type": "CE" | "PE",
                "symbol": "NIFTY25JAN2421000CE",
                "token": "12345",
                "delta": 0.55,
                "gamma": 0.002,
                "theta": -4.5,
                "iv": 18.5,
                "volume": 50000,
                "ltp": 120.50
            }
            OR None if no strike matches filters
        """
        try:
            # Determine option type based on signal
            option_type = 'CE' if signal == 'BUY' else 'PE'
            
            logger.info(f"Selecting {option_type} option for {signal} signal on {underlying}")
            
            # Fetch Greeks
            greeks_data = self._fetch_option_greeks(underlying, expiry_date)
            
            if not greeks_data or 'data' not in greeks_data:
                logger.warning("No Greek data available - SKIP TRADE")
                return None
            
            options = greeks_data['data']
            
            # Filter by option type
            candidates = [opt for opt in options if opt.get('optionType') == option_type]
            
            if not candidates:
                logger.warning(f"No {option_type} options found - SKIP TRADE")
                return None
            
            # Apply Greek Filters
            filters = self.GREEK_FILTERS
            target_delta = filters[option_type]['delta_target']
            
            valid_options = []
            
            for opt in candidates:
                try:
                    delta = float(opt.get('delta', 0))
                    gamma = float(opt.get('gamma', 0))
                    theta = float(opt.get('theta', 0))
                    iv = float(opt.get('impliedVolatility', 0))
                    # Handle volume parsing (API returns string "24048.00", which int() fails on)
                    volume = int(float(opt.get('tradeVolume', 0)))
                    
                    # Check Delta range
                    if option_type == 'CE':
                        if not (filters['CE']['delta_min'] <= delta <= filters['CE']['delta_max']):
                            continue
                    else:  # PE
                        if not (filters['PE']['delta_min'] <= delta <= filters['PE']['delta_max']):
                            continue
                    
                    # Check Gamma
                    if gamma < filters['gamma_min']:
                        continue
                    
                    # Check Theta
                    if abs(theta) > filters['theta_max_abs']:
                        continue
                    
                    # Check IV
                    if iv > filters['iv_max']:
                        continue
                    
                    # Check Volume
                    if volume < filters['volume_min']:
                        continue
                    
                    # All filters passed
                    opt['_delta_diff'] = abs(delta - target_delta)
                    valid_options.append(opt)
                    
                except (ValueError, TypeError, KeyError) as e:
                    logger.warning(f"Invalid Greek data for strike {opt.get('strikePrice')}: {e}")
                    continue
            
            if not valid_options:
                logger.warning(f"No {option_type} options passed Greek filters - SKIP TRADE")
                logger.info(f"Filters applied: {filters}")
                return None
            
            # Sort by Delta closeness to target, then by volume
            valid_options.sort(key=lambda x: (x['_delta_diff'], -int(float(x.get('tradeVolume', 0)))))
            
            best_option = valid_options[0]
            
            result = {
                "strike": int(best_option.get('strikePrice', 0)),
                "option_type": option_type,
                "symbol": best_option.get('symbol', ''),
                "token": best_option.get('token', ''),
                "delta": round(float(best_option.get('delta', 0)), 4),
                "gamma": round(float(best_option.get('gamma', 0)), 4),
                "theta": round(float(best_option.get('theta', 0)), 2),
                "iv": round(float(best_option.get('impliedVolatility', 0)), 2),
                "volume": int(float(best_option.get('tradeVolume', 0))),
                "ltp": round(float(best_option.get('ltp', 0)), 2)
            }
            
            logger.info(f"Selected Option: {result['symbol']} | Delta: {result['delta']} | Volume: {result['volume']}")
            
            return result
            
        except Exception as e:
            logger.error(f"Exception in select_best_option: {e}")
            return None
    
    def get_next_expiry(self, underlying: str, offset_weeks: int = 0) -> Optional[str]:
        """
        Helper: Get next weekly/monthly expiry date
        
        Args:
            underlying: "NIFTY" or "BANKNIFTY"
            offset_weeks: 0 for current week, 1 for next week, etc.
            
        Returns:
            Expiry date string in format "25JAN2024" or None
        """
        try:
            # NIFTY: Thursday, BANKNIFTY: Wednesday
            target_weekday = 3 if underlying == 'NIFTY' else 2  # 0=Monday
            
            today = datetime.now().date()
            days_ahead = (target_weekday - today.weekday()) % 7
            
            if days_ahead == 0 and datetime.now().hour >= 15:
                # After 3 PM on expiry day, move to next week
                days_ahead = 7
            
            # Add offset weeks
            days_ahead += (offset_weeks * 7)
            
            expiry_date = today + timedelta(days=days_ahead)
            
            # Format as "25JAN2024"
            expiry_str = expiry_date.strftime("%d%b%Y").upper()
            
            return expiry_str
            
        except Exception as e:
            logger.error(f"Exception getting next expiry: {e}")
            return None
