"""
WebSocket-based Real-time Price Feed for NIFTY and BANKNIFTY
Uses Angel One SmartAPI WebSocket for efficient, real-time data
"""

import logging
from SmartApi.smartWebSocketV2 import SmartWebSocketV2
import threading
import time

logger = logging.getLogger(__name__)


# Global Status Tracker
TICKER_STATUS = {
    'running': False,
    'connected': False,
    'last_data_time': None,
    'last_nifty': 0,
    'last_banknifty': 0,
    'errors': []
}

class AngelWebSocketTicker:
    """
    WebSocket-based ticker for real-time price updates
    Much more efficient than polling API
    """
    
    def __init__(self, angel_auth, socketio, app_config):
        self.angel_auth = angel_auth
        self.socketio = socketio
        self.app_config = app_config
        self.ws = None
        self.running = False
        self.correlation_id = "stream_1"
        
    def on_data(self, wsapp, message):
        """Handle incoming WebSocket data"""
        try:
            # Update global status
            TICKER_STATUS['connected'] = True
            TICKER_STATUS['last_data_time'] = time.time()
            # SmartAPI WebSocket V2 sends data in dictionary format
            # The SDK automatically parses the binary data
            
            if not message:
                return
            
            # Message format from SmartAPI:
            # {
            #   'subscription_mode': 1,  # 1=LTP, 2=Quote, 3=SnapQuote
            #   'exchange_type': 1,      # 1=NSE, 2=NFO, etc.
            #   'token': '99926000',     # Instrument token
            #   'sequence_number': 123,
            #   'exchange_timestamp': 1234567890,
            #   'last_traded_price': 26328500  # LTP in paise (divide by 100)
            # }
            
            logger.debug(f"📊 WS Data: {message}")
            
            # Extract token and LTP
            token = str(message.get('token', ''))
            ltp_paise = message.get('last_traded_price', 0)
            
            # Convert from paise to rupees
            ltp = ltp_paise / 100.0
            
            # Map token to symbol
            symbol = None
            nifty_token = self.app_config['INSTRUMENTS']['NIFTY']['token']
            banknifty_token = self.app_config['INSTRUMENTS']['BANKNIFTY']['token']
            
            if token == nifty_token:
                symbol = 'NIFTY'
            elif token == banknifty_token:
                symbol = 'BANKNIFTY'
            
            if symbol:
                 # Update Status
                if symbol == 'NIFTY': TICKER_STATUS['last_nifty'] = ltp
                if symbol == 'BANKNIFTY': TICKER_STATUS['last_banknifty'] = ltp
                
                # Emit to frontend via SocketIO
                self.socketio.emit('price_update', {
                    'symbol': symbol,
                    'token': token,
                    'price': ltp
                })
                logger.info(f"✓ Emitted {symbol}: {ltp}")
            else:
                # Option or other token
                self.socketio.emit('price_update', {
                    'symbol': token, # Use Token as Symbol Key for Frontend
                    'token': token,
                    'is_option': True,
                    'price': ltp
                })
                # logger.debug(f"✓ Emitted Option {token}: {ltp}")
                
        except Exception as e:
            logger.error(f"Error processing WS data: {e}", exc_info=True)
    
    def on_open(self, wsapp):
        """Called when WebSocket connection opens"""
        logger.info("✅ Angel One WebSocket Connected")
        
        # Subscribe to NIFTY and BANKNIFTY
        try:
            # Get tokens from config
            nifty_token = self.app_config['INSTRUMENTS']['NIFTY']['token']
            banknifty_token = self.app_config['INSTRUMENTS']['BANKNIFTY']['token']
            
            # Subscribe to LTP mode for both indices
            # Mode 1 = LTP, Mode 2 = Quote, Mode 3 = Snap Quote
            token_list = [
                {
                    "exchangeType": 1,  # NSE
                    "tokens": [nifty_token, banknifty_token]
                }
            ]
            
            self.ws.subscribe(self.correlation_id, 1, token_list)  # Mode 1 = LTP
            logger.info(f"📡 Subscribed to NIFTY ({nifty_token}) and BANKNIFTY ({banknifty_token})")
            
        except Exception as e:
            logger.error(f"Error subscribing to tokens: {e}")

    def subscribe_token(self, token):
        """Dynamic subscription for Options"""
        if not self.ws:
            return
        try:
            token_list = [{"exchangeType": 1, "tokens": [str(token)]}] # 1 = NSE/NFO (Check Exchange Type logic needed?) 
            # WAIT: NFO is ExchangeType 2 usually? 
            # Angel One: NSE=1, NFO=2. 
            # IMPORTANT: We need correct exchange type. 
            # Assuming most options are NFO (2). We will try both or assume NFO for now if it's an option.
            # Ideally pas exchange type.
             
            # Let's try NFO (2) for options.
            token_list = [{"exchangeType": 2, "tokens": [str(token)]}] 
            
            self.ws.subscribe(self.correlation_id, 1, token_list)
            logger.info(f"📡 Subscribed to Option Token: {token}")
        except Exception as e:
            logger.error(f"Error subscribing to option {token}: {e}")
    
    def on_error(self, wsapp, error):
        """Called on WebSocket error"""
        logger.error(f"❌ WebSocket Error: {error}")
        TICKER_STATUS['errors'].append(f"{time.ctime()}: {error}")
    
    def on_close(self, wsapp, close_status_code, close_msg):
        """Called when WebSocket closes"""
        logger.warning(f"❌ WebSocket Closed: {close_status_code} - {close_msg}")
        TICKER_STATUS['connected'] = False
        TICKER_STATUS['errors'].append(f"{time.ctime()}: Closed {close_status_code}")
        
        # Auto-reconnect after 5 seconds
        if self.running:
            logger.info("🔄 Reconnecting in 5 seconds...")
            time.sleep(5)
            self.start()
    
    def start(self):
        """Start the WebSocket ticker"""
        try:
            # Wait for authentication
            inst = self.angel_auth.get_instance()
            if not inst:
                logger.warning("⚠️ Not logged in yet, waiting...")
                return False
            
            # Get auth tokens
            auth_token = self.angel_auth.auth_data.get('jwtToken')
            api_key = self.app_config['ANGEL_API_KEY']
            client_code = self.angel_auth.auth_data.get('clientcode')
            feed_token = self.angel_auth.auth_data.get('feedToken')
            
            if not all([auth_token, api_key, client_code, feed_token]):
                logger.error("❌ Missing authentication data for WebSocket")
                return False
            
            logger.info("🔌 Initializing Angel One WebSocket...")
            
            # Initialize SmartWebSocket
            self.ws = SmartWebSocketV2(
                auth_token=auth_token,
                api_key=api_key,
                client_code=client_code,
                feed_token=feed_token
            )
            
            # Set callbacks
            self.ws.on_open = self.on_open
            self.ws.on_data = self.on_data
            self.ws.on_error = self.on_error
            self.ws.on_close = self.on_close
            
            self.running = True
            TICKER_STATUS['running'] = True
            
            # Connect (this is blocking, so run in thread)
            logger.info("🚀 Connecting to Angel One WebSocket...")
            self.ws.connect()
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to start WebSocket ticker: {e}")
            return False
    
    def stop(self):
        """Stop the WebSocket ticker"""
        self.running = False
        if self.ws:
            try:
                self.ws.close_connection()
                logger.info("🛑 WebSocket ticker stopped")
            except Exception as e:
                logger.error(f"Error stopping WebSocket: {e}")


def start_websocket_ticker_thread(angel_auth, socketio, app_config):
    """
    Start WebSocket ticker in a background thread
    Returns: (thread, ticker_instance)
    """
    # Create instance here
    ticker = AngelWebSocketTicker(angel_auth, socketio, app_config)
    
    def run():
        logger.info("🎬 WebSocket Ticker Thread Initiated")
        
        while True:
            try:
                # Attempt to ensure we are logged in (load from cache or new login)
                if not angel_auth.auth_data or not angel_auth.auth_data.get('jwtToken'):
                    try:
                        # This triggers connection/login logic if not already done
                        angel_auth.get_instance()
                    except Exception as e:
                        logger.warning(f"Auto-login attempt failed: {e}")

                # Check if we have valid auth tokens
                if not angel_auth.auth_data or not angel_auth.auth_data.get('jwtToken'):
                    logger.info("⏳ WebSocket Ticker waiting for User Login...")
                    time.sleep(5)
                    continue
                
                # Try to start ticker
                logger.info("🔐 Auth Data Found - Attempting to Start WebSocket...")
                if ticker.start():
                    logger.info("✅ WebSocket Ticker Running Successfully")
                    break # Exit the start loop (ticker runs in its own logic now)
                else:
                    logger.warning("⚠️ WebSocket Start Failed - Retrying in 10s...")
                    time.sleep(10)
                    
            except Exception as e:
                logger.error(f"❌ WebSocket Thread Error: {e}")
                time.sleep(10)
    
    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread, ticker
