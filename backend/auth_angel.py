
from SmartApi import SmartConnect
import pyotp
import os
import json
import logging
from datetime import datetime, date

logger = logging.getLogger(__name__)

class AngelAuth:
    def __init__(self, api_key, client_id, pin, totp_key):
        self.api_key = api_key
        self.client_id = client_id
        self.pin = pin
        self.totp_key = totp_key
        self.smart_api = None
        self.auth_data = {}
        self.token_file = "angel_tokens.json"

    def initialize(self):
        """Initialize SmartAPI instance"""
        if not self.smart_api:
            self.smart_api = SmartConnect(api_key=self.api_key)

    def login(self):
        """Login and return session, message"""
        try:
            if not all([self.api_key, self.client_id, self.pin, self.totp_key]):
                return False, "Credentials missing in Config/Env"

            # Force fresh instance for new login to avoid stale state
            self.smart_api = SmartConnect(api_key=self.api_key)
            
            # Try to load existing valid token
            if self._load_token():
                logger.info("Using cached Angel One session")
                try:
                    self.smart_api.setAccessToken(self.auth_data['jwtToken'])
                    self.smart_api.setFeedToken(self.auth_data['feedToken'])
                    
                    # Verify by fetching profile (Cheap call)
                    profile = self.smart_api.getProfile(self.auth_data['refreshToken'])
                    if profile and profile.get('status'):
                        logger.info(f"Token Verified. Welcome {profile.get('data', {}).get('name', 'User')}")
                        return True, "Logged in via Cache"
                    else:
                        logger.warning("Cached token expired or invalid (Profile check failed)")
                except Exception as e:
                    logger.warning(f"Cached token invalid: {e}")
            
            # New Login
            logger.info("Initiating new Angel One login")
            try:
                totp = pyotp.TOTP(self.totp_key).now()
            except Exception as e:
                return False, f"TOTP Generation Failed: {e}"

            data = self.smart_api.generateSession(self.client_id, self.pin, totp)
            
            if data['status']:
                self.auth_data = data['data']
                self._save_token()
                
                # CRITICAL FIX: Explicitly set tokens on the instance
                # Some SDK versions do not auto-set this on generateSession
                try:
                    self.smart_api.setAccessToken(self.auth_data['jwtToken'])
                    self.smart_api.setFeedToken(self.auth_data['feedToken'])
                    logger.info("✅ Tokens explicitly set on SmartApi instance")
                except Exception as e:
                    logger.error(f"Failed to set tokens on instance: {e}")

                logger.info("Angel One Login Successful")
                return True, "Login Successful"
            else:
                logger.error(f"Login Failed: {data['message']}")
                return False, f"Angel Error: {data['message']}"
                
        except Exception as e:
            logger.error(f"Login Exception: {e}")
            return False, f"System Error: {str(e)}"
            
    def _save_token(self):
        """Save auth tokens to file with date for daily validation"""
        try:
            abs_path = os.path.join(os.getcwd(), self.token_file)
            # Add timestamp and date for daily token validation
            self.auth_data['timestamp'] = datetime.now().isoformat()
            self.auth_data['saved_date'] = datetime.now().strftime('%Y-%m-%d')
            
            with open(abs_path, 'w') as f:
                json.dump(self.auth_data, f, indent=2)
            
            logger.info(f"✅ Session tokens saved (Date: {self.auth_data['saved_date']})")
        except Exception as e:
            logger.error(f"Error saving token: {e}")

    def _load_token(self):
        """Load and validate cached token - only reuse if same day and still valid"""
        try:
            abs_path = os.path.join(os.getcwd(), self.token_file)
            if not os.path.exists(abs_path):
                logger.info("No cached session found")
                return False
                
            with open(abs_path, 'r') as f:
                data = json.load(f)
            
            # Check if token is from today
            saved_date = data.get('saved_date')
            today = datetime.now().strftime('%Y-%m-%d')
            
            if saved_date != today:
                logger.info(f"📅 Cached session from {saved_date}, today is {today}")
                logger.info("🔄 Date changed - will perform fresh login")
                return False
            
            # Token is from today, load it
            self.auth_data = data
            logger.info(f"✅ Loaded cached session from {saved_date} (same day - reusing)")
            return True
            
        except Exception as e:
            logger.warning(f"Failed to load cached token: {e}")
            return False


    def get_instance(self):
        if not self.smart_api:
            self.login()
        return self.smart_api
        
    def get_option_greeks(self, symbol, expiry):
        """
        Fetch Option Greeks (Safe Stub).
        Standard SmartAPI Python SDK does NOT have getOptionGreek.
        If you have a custom wrapper, replace this. 
        For now, returns None to indicate unavailable, allowing services to fallback.
        """
        if hasattr(self.smart_api, 'getOptionGreek'):
             try:
                 return self.smart_api.getOptionGreek(symbol, expiry)
             except Exception as e:
                 logger.error(f"Greeks API Call Failed: {e}")
                 return None
        
        # Not supported
        return None
