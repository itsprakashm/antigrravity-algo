"""
PRODUCTION-GRADE WEBSOCKET PRICE SERVICE
==========================================

Single source of truth for ALL real-time prices:
- NIFTY/BANKNIFTY Futures
- ATM Options (CE & PE)
- Active Trade Options

STRICT RULES:
- NO REST API calls for live prices
- Futures LTP used for ATM calculation
- Dynamic subscription/unsubscription
- Instrument tokens from master file ONLY
"""

import logging
from SmartApi.smartWebSocketV2 import SmartWebSocketV2
import threading
import time
from datetime import datetime
from typing import Dict, Set, Callable, Optional

logger = logging.getLogger(__name__)

# Dedicated logger for Request/Response tracing
ws_trace_logger = logging.getLogger('websocket_trace')
ws_trace_logger.setLevel(logging.DEBUG)
ws_trace_logger.propagate = False  # Prevent propagation to root logger (console)
if not ws_trace_logger.handlers:
    fh = logging.FileHandler("websocket_request.log", encoding='utf-8')
    fh.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s'))
    ws_trace_logger.addHandler(fh)


class WebSocketPriceService:
    """
    Central WebSocket manager for all real-time price data.
    
    Features:
    - Automatic reconnection
    - Dynamic subscription management
    - ATM strike tracking
    - Active trade tracking
    - Thread-safe price storage
    """
    
    def __init__(self, angel_auth, socketio, app_config, instrument_master_resolver, atm_service, mysql_db=None):
        self.angel_auth = angel_auth
        self.socketio = socketio
        self.app_config = app_config
        self.instrument_resolver = instrument_master_resolver
        self.atm_service = atm_service
        self.mysql_db = mysql_db  # MySQL service for data storage
        
        # Log MySQL initialization status
        if self.mysql_db:
            logger.info("✅ WebSocket Service: MySQL database service connected")
        else:
            logger.warning("⚠️ WebSocket Service: MySQL database service NOT available")
        
        self.ws = None
        self.running = False
        self.connected = False
        self.correlation_id = "algo_stream_1"
        
        # Price Storage (Thread-Safe)
        self._lock = threading.RLock()
        self.prices = {}  # {token: {'symbol': str, 'price': float, 'timestamp': datetime}}
        
        # Subscription tracking
        self.subscribed_tokens = set()  # Currently subscribed tokens
        self.futures_tokens = {}  # {'NIFTY': token, 'BANKNIFTY': token}
        self.spot_tokens = {}     # {'NIFTY': token, 'BANKNIFTY': token}
        self.atm_option_tokens = {}  # {'NIFTY': {'CE': token, 'PE': token}, ...}
        self.active_trade_tokens = set()  # Tokens for open positions
        
        # ATM tracking
        self.current_atm_strikes = {}  # {'NIFTY': 23500, 'BANKNIFTY': 51000}
        
        # Callbacks
        self.on_price_update_callbacks = []  # List of callback functions
        
    def register_price_callback(self, callback: Callable):
        """Register a callback to be called on every price update"""
        self.on_price_update_callbacks.append(callback)
        
    def get_price(self, token: str, max_age_seconds: int = 10) -> Optional[float]:
        """
        Thread-safe price retrieval with FRESHNESS CHECK.
        
        Args:
           token: Instrument token
           max_age_seconds: Max allowed age of price data (Fail-fast rule)
           
        Returns:
           Price if found and fresh, else None
        """
        with self._lock:
            data = self.prices.get(token)
            if not data:
                return None
                
            # FRESHNESS CHECK (Rule 5: Fail-Fast on Lag)
            age = (datetime.now() - data['timestamp']).total_seconds()
            if age > max_age_seconds:
                # Log only periodically to avoid spamming
                if age < max_age_seconds + 5: 
                    logger.warning(f"⚠️ Stale Price Data for {token}: {age:.1f}s old (Max {max_age_seconds}s)")
                return None
            
            return data['price']
            
    def get_futures_price(self, symbol: str) -> Optional[float]:
        """Get current futures price for NIFTY or BANKNIFTY"""
        token = self.futures_tokens.get(symbol)
        return self.get_price(token) if token else None
        
    def get_atm_option_price(self, symbol: str, option_type: str) -> Optional[float]:
        """Get ATM option price (CE or PE)"""
        token = self.atm_option_tokens.get(symbol, {}).get(option_type)
        return self.get_price(token) if token else None
        
    def calculate_atm_strike(self, futures_price: float, symbol: str) -> int:
        """Calculate ATM strike using the dedicated ATM service"""
        return self.atm_service.calculate_atm_strike(futures_price, symbol)
        
    def update_atm_subscriptions(self, symbol: str, futures_price: float, expiry: str):
        """
        Update ATM option subscriptions if strike changed.
        
        Rules:
        - Only update if strike actually changed
        - Unsubscribe old ATM strikes
        - Subscribe new ATM strikes
        - Do NOT spam subscriptions
        """
        new_atm = self.calculate_atm_strike(futures_price, symbol)
        current_atm = self.current_atm_strikes.get(symbol)
        
        if new_atm == current_atm:
            return  # No change, skip
            
        logger.info(f"🔄 ATM Strike Changed: {symbol} {current_atm} → {new_atm}")
        
        # Get old tokens (before update)
        old_tokens = set()
        if current_atm and symbol in self.atm_option_tokens:
            old_tokens = set(self.atm_option_tokens[symbol].values())
        
        # Resolve new tokens from Instrument Master
        try:
            ce_token = self.instrument_resolver.get_option_token(
                symbol, expiry, new_atm, 'CE'
            )
            pe_token = self.instrument_resolver.get_option_token(
                symbol, expiry, new_atm, 'PE'
            )
            
            if not ce_token or not pe_token:
                logger.error(f"❌ Failed to resolve ATM tokens for {symbol} {new_atm}")
                return
                
            # Update tracking
            self.atm_option_tokens[symbol] = {'CE': ce_token, 'PE': pe_token}
            self.current_atm_strikes[symbol] = new_atm
            
            # Subscribe new ATM strikes
            new_tokens = {ce_token, pe_token}
            tokens_to_subscribe = new_tokens - self.subscribed_tokens
            
            if tokens_to_subscribe:
                self._subscribe_tokens(list(tokens_to_subscribe), exchange_type=2)  # NFO
                
            # Unsubscribe old ATM strikes (only if not in active trades)
            tokens_to_unsubscribe = old_tokens - new_tokens - self.active_trade_tokens
            if tokens_to_unsubscribe:
                self._unsubscribe_tokens(list(tokens_to_unsubscribe), exchange_type=2)
                
            logger.info(f"✅ {symbol} ATM Updated: {new_atm} CE/PE subscribed")
            
        except Exception as e:
            logger.error(f"❌ ATM Subscription Update Failed: {e}", exc_info=True)
            
    def subscribe_active_trade(self, token: str, symbol: str):
        """
        Subscribe to active trade option (if not already subscribed).
        
        Rule: Keep subscribed until trade exits
        """
        if token in self.subscribed_tokens:
            logger.debug(f"Already subscribed to {symbol} ({token})")
            return
            
        self.active_trade_tokens.add(token)
        self._subscribe_tokens([token], exchange_type=2)  # NFO
        logger.info(f"✅ Active Trade Subscribed: {symbol} ({token})")
        
    def unsubscribe_active_trade(self, token: str):
        """
        Unsubscribe from active trade option after exit.
        
        Rule: Do NOT unsubscribe if it's current ATM
        """
        if token not in self.active_trade_tokens:
            return
            
        self.active_trade_tokens.discard(token)
        
        # Check if this token is currently ATM (don't unsubscribe)
        is_atm = False
        for sym_atm in self.atm_option_tokens.values():
            if token in sym_atm.values():
                is_atm = True
                break
                
        if not is_atm:
            self._unsubscribe_tokens([token], exchange_type=2)
            logger.info(f"✅ Active Trade Unsubscribed: ({token})")
            
    def _subscribe_tokens(self, tokens: list, exchange_type: int = 1):
        """Internal: Subscribe to tokens"""
        # Always update tracking set
        self.subscribed_tokens.update(tokens)
        
        if not self.ws or not self.connected:
            logger.info(f"⏳ WebSocket disconnected. Queued {len(tokens)} tokens for subscription later.")
            return
            
        try:
            token_list = [{"exchangeType": exchange_type, "tokens": tokens}]
            
            # LOG REQUEST
            ws_trace_logger.info(f"📤 REQ [SUB]: action=1, mode=1, correlationID={self.correlation_id}, tokens={tokens}")
            
            self.ws.subscribe(self.correlation_id, 1, token_list)  # Mode 1 = LTP
            logger.debug(f"📡 Subscribed to {len(tokens)} tokens")
        except Exception as e:
            logger.error(f"❌ Subscription failed: {e}")
            
    def _unsubscribe_tokens(self, tokens: list, exchange_type: int = 1):
        """Internal: Unsubscribe from tokens"""
        if not self.ws or not self.connected:
            return
            
        try:
            token_list = [{"exchangeType": exchange_type, "tokens": tokens}]
            
            # LOG REQUEST
            ws_trace_logger.info(f"📤 REQ [UNSUB]: action=0, correlationID={self.correlation_id}, tokens={tokens}")
            
            self.ws.unsubscribe(self.correlation_id, 1, token_list)
            self.subscribed_tokens.difference_update(tokens)
            logger.debug(f"📡 Unsubscribed from {len(tokens)} tokens")
        except Exception as e:
            logger.error(f"❌ Unsubscription failed: {e}")
            
    def _on_data(self, wsapp, message):
        """WebSocket data handler"""
        # LOG RESPONSE to TRACE LOGGER
        ws_trace_logger.debug(f"📥 RES: {message}")
        
        # LOG RESPONSE to CONSOLE (User Request: "log websocket response")
        # Log only ticks/quotes to avoid flooding heartbeat logs
        if 'token' in message or 'ltp' in message:
             logger.info(f"📥 WS DATA: {message}")
        
        try:
            if not message:
                return
                
            # RESILIENT KEY PARSING
            token = str(message.get('token') or message.get('tk') or '')
            
            # Try multiple LTP keys (case sensitivity and naming varies across SDK versions)
            ltp_paise = (
                message.get('last_traded_price') or 
                message.get('ltp') or 
                message.get('lastTradePrice') or 
                message.get('lp') or 
                0
            )
            
            ltp = float(ltp_paise) / 100.0  # Convert paise to rupees
            
            if not token or ltp <= 0:
                if not message.get('heartbeat'):  # Ignore heartbeat messages
                    ws_trace_logger.warning(f"⚠️ Unparseable message or zero LTP: {message}")
                return
                
            # Store price (thread-safe)
            with self._lock:
                # Determine symbol from token
                symbol = self._resolve_symbol_from_token(token)
                
                self.prices[token] = {
                    'symbol': symbol,
                    'price': ltp,
                    'timestamp': datetime.now()
                }

            # Emit to frontend via SocketIO
            if symbol:
                self.socketio.emit('price_update', {
                    'token': token,
                    'symbol': symbol,
                    'price': ltp,
                    'type': self._get_instrument_type(token)
                })
                
            # Call registered callbacks
            for callback in self.on_price_update_callbacks:
                try:
                    callback(token, symbol, ltp)
                except Exception as e:
                    logger.error(f"Callback error: {e}")
            
            # Store in MySQL database (non-blocking)
            if self.mysql_db and symbol:
                try:
                    # Extract additional data from message
                    volume = message.get('volume') or message.get('v') or 0
                    oi = message.get('oi') or message.get('open_interest') or 0
                    
                    result = self.mysql_db.store_market_price({
                        'timestamp': datetime.now(),
                        'symbol': symbol.split('_')[0] if '_' in symbol else symbol,
                        'instrument_type': self._get_instrument_type(token),
                        'token': token,
                        'trading_symbol': symbol,
                        'ltp': ltp,
                        'volume': volume,
                        'oi': oi,
                        'exchange': 'NFO' if self._get_instrument_type(token) != 'SPOT' else 'NSE'
                    })
                    
                    # Log first successful insertion
                    if not hasattr(self, '_mysql_logged'):
                        logger.info(f"✅ First MySQL price stored: {symbol} = ₹{ltp}")
                        self._mysql_logged = True
                        
                except Exception as e:
                    # Log MySQL errors at warning level to help debug
                    logger.warning(f"⚠️ MySQL store failed for {symbol}: {e}")
                    
            # Auto-update ATM if futures price changed
            if token in self.futures_tokens.values():
                symbol = [k for k, v in self.futures_tokens.items() if v == token][0]
                # Get current expiry from instrument resolver
                expiry = self.instrument_resolver.get_current_expiry(symbol)
                if expiry:
                    self.update_atm_subscriptions(symbol, ltp, expiry)
                    
        except Exception as e:
            logger.error(f"❌ WS Data Handler Error: {e}", exc_info=True)
            
    def _resolve_symbol_from_token(self, token: str) -> str:
        """Resolve human-readable symbol from token"""
        # Check futures
        for sym, tok in self.futures_tokens.items():
            if tok == token:
                return f"{sym}_FUT"

        # Check Spot Indices
        for sym, tok in self.spot_tokens.items():
            if tok == token:
                return f"{sym}_SPOT"
                
        # Check ATM options
        for sym, options in self.atm_option_tokens.items():
            for opt_type, tok in options.items():
                if tok == token:
                    strike = self.current_atm_strikes.get(sym, 0)
                    return f"{sym}_{strike}_{opt_type}"
                    
        # Check active trades (try to resolve from instrument master)
        if token in self.active_trade_tokens:
            name = self.instrument_resolver.get_trading_symbol_from_token(token)
            return name if name else f"OPTION_{token}"
            
        return f"TOKEN_{token}"
        
    def _get_instrument_type(self, token: str) -> str:
        """Get instrument type (FUTURES, ATM_OPTION, ACTIVE_TRADE)"""
        if token in self.futures_tokens.values():
            return 'FUTURES'
        for options in self.atm_option_tokens.values():
            if token in options.values():
                return 'ATM_OPTION'
        if token in self.active_trade_tokens:
            return 'ACTIVE_TRADE'
        return 'UNKNOWN'
        
    def _on_open(self, wsapp):
        """WebSocket open handler"""
        logger.info("✅ WebSocket Connected")
        self.connected = True
        self.socketio.emit('ws_status', {'status': 'CONNECTED'})
        
        # 1. Subscribe to Spot Indices (NSE CM - ExchangeType 1)
        try:
            nifty_spot = self.app_config['INSTRUMENTS']['NIFTY']['token']
            bn_spot = self.app_config['INSTRUMENTS']['BANKNIFTY']['token']
            
            if nifty_spot and bn_spot:
                self.spot_tokens = {
                    'NIFTY': nifty_spot,
                    'BANKNIFTY': bn_spot
                }
                self._subscribe_tokens([nifty_spot, bn_spot], exchange_type=1)
                logger.info(f"📡 Subscribed to Spot Indices: NIFTY={nifty_spot}, BANKNIFTY={bn_spot}")
        except Exception as e:
            logger.error(f"❌ Spot Index subscription failed: {e}")

        # 2. Subscribe to NIFTY and BANKNIFTY Futures (NSE FO - ExchangeType 2)
        try:
            nifty_fut_token = self.instrument_resolver.get_futures_token('NIFTY')
            banknifty_fut_token = self.instrument_resolver.get_futures_token('BANKNIFTY')
            
            if nifty_fut_token and banknifty_fut_token:
                self.futures_tokens = {
                    'NIFTY': nifty_fut_token,
                    'BANKNIFTY': banknifty_fut_token
                }
                
                logger.info(f"🔍 Resolved Futures: NIFTY={nifty_fut_token}, BANKNIFTY={banknifty_fut_token}")
                
                # Subscribe to futures (NSE-FO exchange type = 2)
                self._subscribe_tokens([nifty_fut_token, banknifty_fut_token], exchange_type=2)
                logger.info(f"📡 Initial subscription request sent for Futures")
            else:
                logger.error("❌ Could not resolve Futures tokens from DB!")
                self.socketio.emit('error', {'msg': 'Futures tokens not found'})
                
        except Exception as e:
            logger.error(f"❌ Initial subscription failed: {e}")

        # 3. Subscribe to India VIX (NSE CM - ExchangeType 1)
        try:
            india_vix_token = "26017"  # India VIX token
            self._subscribe_tokens([india_vix_token], exchange_type=1)
            logger.info(f"📊 Subscribed to India VIX (Token: {india_vix_token})")
        except Exception as e:
            logger.error(f"❌ India VIX subscription failed: {e}")

        # 3. Resubscribe Pending / Active Tokens
        # Logic: If we have tokens in self.subscribed_tokens that are NOT yet sent (e.g. from active trades)
        # The above calls to _subscribe_tokens handled Futures and Spots.
        # Now we handle anything else (Active Trades, Manual Subs) that might be in the set
        try:
             # Identify remaining tokens to sub
             known_spots = set(self.spot_tokens.values())
             known_futs = set(self.futures_tokens.values())
             # Active trade tokens are usually NFO
             
             remaining = self.subscribed_tokens - known_spots - known_futs
             if remaining:
                 logger.info(f"🔄 Resubscribing {len(remaining)} pending/active tokens...")
                 # Assuming NFO for all remaining (Options)
                 self._subscribe_tokens(list(remaining), exchange_type=2)
                 
        except Exception as e:
             logger.error(f"❌ Pending Resubscription failed: {e}")
            
    def _on_error(self, wsapp, error):
        """WebSocket error handler"""
        logger.error(f"❌ WebSocket Error: {error}")
        
    def _on_close(self, wsapp, close_status_code, close_msg):
        """WebSocket close handler"""
        logger.warning(f"❌ WebSocket Closed: {close_status_code} - {close_msg}")
        self.connected = False
        self.socketio.emit('ws_status', {'status': 'DISCONNECTED', 'reason': close_msg})
        
        # Clear subscriptions (will re-subscribe on reconnect)
        # self.subscribed_tokens.clear() # DO NOT CLEAR - WE WANT TO RESUBSCRIBE
        
        # Auto-reconnect
        if self.running:
            logger.info("🔄 Reconnecting in 5 seconds...")
            time.sleep(5)
            self.start()
            
    def start(self):
        """Start WebSocket connection"""
        try:
            inst = self.angel_auth.get_instance()
            if not inst:
                logger.warning("⚠️ Not logged in")
                return False
                
            auth_token = self.angel_auth.auth_data.get('jwtToken')
            api_key = self.app_config['ANGEL_API_KEY']
            client_code = self.angel_auth.auth_data.get('clientcode')
            feed_token = self.angel_auth.auth_data.get('feedToken')
            
            if not all([auth_token, api_key, client_code, feed_token]):
                logger.error("❌ Missing auth data")
                return False
                
            logger.info("🔌 Initializing WebSocket...")
            
            self.ws = SmartWebSocketV2(
                auth_token=auth_token,
                api_key=api_key,
                client_code=client_code,
                feed_token=feed_token
            )
            
            self.ws.on_open = self._on_open
            self.ws.on_data = self._on_data
            self.ws.on_error = self._on_error
            self.ws.on_close = self._on_close
            
            self.running = True
            logger.info("🚀 Connecting WebSocket...")
            self.ws.connect()
            
            return True
            
        except Exception as e:
            logger.error(f"❌ WebSocket start failed: {e}")
            return False
            
    def stop(self):
        """Stop WebSocket"""
        self.running = False
        if self.ws:
            try:
                self.ws.close_connection()
                logger.info("🛑 WebSocket stopped")
            except Exception as e:
                logger.error(f"Error stopping WebSocket: {e}")
                
    def is_connected(self) -> bool:
        """Check if WebSocket is connected"""
        return self.connected
        
    def get_all_prices(self) -> Dict:
        """Get all current prices (thread-safe)"""
        with self._lock:
            return self.prices.copy()
