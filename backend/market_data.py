
import threading
import time
import logging
from SmartApi import SmartConnect
from config import Config

logger = logging.getLogger(__name__)

class MarketDataManager:
    def __init__(self, angel_auth):
        self.angel_auth = angel_auth
        self.ws = None
        self.tokens_to_subscribe = []
        self.latest_prices = {} # {token: price}
        self.listeners = [] # Callbacks

    def subscribe(self, tokens):
        self.tokens_to_subscribe = tokens
        # In a real impl, we update the active WS subscription here

    def start_websocket(self):
        def on_ticks(ws, ticks):
            for tick in ticks:
                # Parse 
                token = tick.get('token')
                ltp = tick.get('ltp')
                self.latest_prices[token] = ltp
                self.notify_listeners(token, ltp)

        # Basic boilerplate for Angel WS (using smartapi-python generic or websocket-client)
        # Note: Production grade needs strict reconnection logic (e.g. while loop)
        t = threading.Thread(target=self._run_ws_loop)
        t.daemon = True
        t.start()

    def _run_ws_loop(self):
        while True:
            try:
                # Login and Connect logic here
                # Mocking the loop for this file structure context
                # Real impl would use SmartWebSocketV2
                time.sleep(1)
            except Exception:
                time.sleep(5)

    def get_ltp(self, token):
        return self.latest_prices.get(token, 0)
        
    def add_listener(self, callback):
        self.listeners.append(callback)

    def notify_listeners(self, token, price):
        for callback in self.listeners:
            try:
                callback(token, price)
            except:
                pass
