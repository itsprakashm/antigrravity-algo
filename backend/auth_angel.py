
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
            if not self.api_key:
                return False, "API Key missing in Config/Env"

            self.initialize()
            
            # Try to load existing valid token first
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
            
            # Fallback to New Login
            if not all([self.client_id, self.pin, self.totp_key]):
                 return False, "Login Creds (PIN/TOTP) missing for Re-Login"
                 
            logger.info("Initiating new Angel One login")
            try:
                totp = pyotp.TOTP(self.totp_key).now()
            except Exception as e:
                return False, f"TOTP Generation Failed: {e}"

            data = self.smart_api.generateSession(self.client_id, self.pin, totp)
            
            if data['status']:
                self.auth_data = data['data']
                self._save_token()
                logger.info("Angel One Login Successful")
                return True, "Login Successful"
            else:
                logger.error(f"Login Failed: {data['message']}")
                return False, f"Angel Error: {data['message']}"
                
        except Exception as e:
            logger.error(f"Login Exception: {e}")
            return False, f"System Error: {str(e)}"
            
    def _save_token(self):
        try:
            abs_path = os.path.join(os.getcwd(), self.token_file)
            with open(abs_path, 'w') as f:
                # Add timestamp to manage expiry (approx 24h usually, but safe to refresh daily)
                self.auth_data['timestamp'] = datetime.now().isoformat()
                json.dump(self.auth_data, f)
        except Exception as e:
            logger.error(f"Error saving token: {e}")

    def _load_token(self):
        try:
            abs_path = os.path.join(os.getcwd(), self.token_file)
            if not os.path.exists(abs_path):
                return False
                
            with open(abs_path, 'r') as f:
                data = json.load(f)
                
            # Check if token is from today
            saved_date = datetime.fromisoformat(data['timestamp']).date()
            if saved_date != date.today():
                logger.info("Token expired (old date)")
                return False
                
            self.auth_data = data
            return True
        except Exception as e:
            logger.error(f"Error loading token: {e}")
            return False

    def get_instance(self):
        """Get SmartAPI instance, attempting login if needed"""
        if not self.smart_api:
            success, msg = self.login()
            if not success or not self.smart_api:
                logger.error(f"Failed to get Angel Instance: {msg}")
                # Return None but logging is handled. Caller must handle None.
                return None
        return self.smart_api
        
    def get_option_greeks(self, symbol, expiry):
        """
        Fetch Option Greeks.
        Since SmartAPI doesn't have a direct Greeks method in python SDK (usually),
        we check if we can simulate it or if you have a specific endpoint.
        IF NOT SUPPORTED: Return Dummy or Use underlying implementation if custom.
        
        NOTE: Standard SmartAPI Python SDK does NOT have getOptionGreek.
        We will return a dummy payload or try a request if you have the endpoint.
        For this implementation, assuming you want to handle it safely:
        """
        # TODO: Replace with real API call if available. 
        # Currently standard SmartConnect does not expose this directly without extension.
        # We will return empty to handle the error gracefully or mock it.
        return {'status': False, 'message': 'Greeks not supported in this SDK version', 'data': []}
