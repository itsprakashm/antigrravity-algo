import sys
import os
import time
import logging
import threading
from datetime import datetime, timedelta
import pandas as pd
from unittest.mock import MagicMock

# Add backend to path
sys.path.append(os.path.join(os.getcwd(), 'backend'))

from backend.app import app, db
from backend.live_engine import LiveTradingEngine
from backend.models import TradeInfo
from backend.config import Config

# Setup Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

# --- MOCKS ---

class MockWebSocketService:
    def __init__(self):
        self.connected = True
        self.prices = {}
        self.instrument_resolver = MagicMock()
        # Mock Token Resolution
        self.instrument_resolver.get_current_expiry.return_value = "28JAN2026"
        self.instrument_resolver.get_option_token.return_value = "OPT_TOKEN_123"
        self.instrument_resolver.get_trading_symbol_from_token.return_value = "NIFTY28JAN26000CE"
        
    def is_connected(self):
        return self.connected
        
    def start(self):
        pass
        
    def get_price(self, token, max_age_seconds=60):
        # Return mocked price or None
        return self.prices.get(token)

    def _subscribe_tokens(self, tokens, exchange_type=1):
        pass

class MockHistoricalService:
    def get_candles(self, token, exchange, interval, start_date, end_date, use_cache=True):
        # Return a Bullish Pattern DataFrame
        dates = pd.date_range(end=datetime.now(), periods=50, freq='5min')
        data = []
        base_price = 25000
        for i, d in enumerate(dates):
            # Create a strong uptrend
            open_p = base_price + (i * 10)
            close_p = open_p + 8
            data.append({
                'date': d,
                'open': open_p, 
                'high': close_p + 2, 
                'low': open_p - 2, 
                'close': close_p, 
                'volume': 100000
            })
        return pd.DataFrame(data)

class MockExecutionManager:
    def __init__(self):
        self.is_paper = True
        
    def place_order(self, symbol, token, side, quantity, price=0, product='INTRADAY'):
        logger.info(f"📝 MOCK ORDER PLACED: {side} {symbol} Qty={quantity} @ {price}")
        # Create DB Record immediately
        new_trade = TradeInfo(
            symbol='NIFTY',
            instrument_token=token,
            trading_symbol=symbol,
            side=side,
            quantity=quantity,
            entry_price=price if price > 0 else 100.0, # Mock fill price
            status='OPEN',
            is_paper=True,
            entry_time=datetime.now(),
            stop_loss=90.0, # Mock SL
            target=120.0,   # Mock Target
            trailing_sl=95.0
        )
        db.session.add(new_trade)
        db.session.commit()
        return new_trade

    def close_position(self, trade_id, exit_price, reason):
        logger.info(f"📝 MOCK ORDER CLOSED: Trade {trade_id} @ {exit_price} Reason: {reason}")
        trade = TradeInfo.query.get(trade_id)
        if trade:
            trade.status = 'CLOSED'
            trade.exit_price = exit_price
            trade.exit_reason = reason
            trade.exit_time = datetime.now()
            trade.pnl = (exit_price - trade.entry_price) * trade.quantity
            db.session.commit()
        return trade

# --- SIMULATION ---

def run_simulation():
    logger.info("🎬 Starting Live Market Simulation...")
    
    # 0. Setup Context and DB
    ctx = app.app_context()
    ctx.push()
    
    # Clear existing trades for clean slate
    TradeInfo.query.delete()
    db.session.commit()
    
    # 1. Initialize Mocks
    ws_service = MockWebSocketService()
    historical_service = MockHistoricalService()
    execution_manager = MockExecutionManager()
    
    # Real Strategy Engine (We want to test logic)
    # We need to mock Vix/Pcr/Auth for StrategyEngine instantiation if needed
    # But LiveEngine takes a strategy_engine instance.
    # Let's import the real one but maybe mock its internal dependencies if complex.
    from backend.strategy_engine import StrategyEngine
    strategy_engine = StrategyEngine() 
    
    # 2. Initialize Live Engine
    # We pass None for things we don't use or have mocked above
    engine = LiveTradingEngine(
        app=app,
        angel_auth=MagicMock(),
        strategy_engine=strategy_engine,
        execution_manager=execution_manager,
        data_loader=MagicMock(),
        ws_price_service=ws_service,
        historical_service=historical_service,
        vix_service=MagicMock() # Mock VIX to always return ALLOW
    )
    
    # Mock VIX check to pass
    engine.vix_service.check_trade_permission.return_value = (True, "OK")
    engine.pcr_service.check_trade_permission = MagicMock(return_value=(True, "OK"))
    
    # 3. Simulate "Market Open" Time
    # We need to patch datetime.now() used inside LiveEngine, OR just modify the time check logic temporarily?
    # Modifying the method is easier for test.
    original_run_cycle = engine.run_cycle
    
    # 4. Simulation Loop
    
    # SCENARIO 1: No Trades, Strong Signal -> BUY
    logger.info("\n--- SCENARIO 1: Entry Signal ---")
    
    # Set Fake Price for Futures (Token 99926000 for NIFTY used in config)
    # Config.INSTRUMENTS['NIFTY']['token']
    nifty_fut_token = Config.INSTRUMENTS['NIFTY']['token']
    ws_service.prices[nifty_fut_token] = 25500 # Strong price
    
    # Set Fake Price for Option (Token OPT_TOKEN_123)
    ws_service.prices["OPT_TOKEN_123"] = 100.0
    
    # Force run one cycle
    # We manually call process_instrument to bypass time checks
    engine.process_instrument('NIFTY', datetime.now().replace(hour=10, minute=15))
    
    # Check DB
    trade = TradeInfo.query.filter_by(status='OPEN').first()
    if trade:
        logger.info(f"✅ Trade Entered Successfully: {trade.trading_symbol} @ {trade.entry_price}")
    else:
        logger.error("❌ Trade Entry Failed!")
        return

    # SCENARIO 2: Trailing Stop Loss Update
    logger.info("\n--- SCENARIO 2: Price Moves Up (TSL Update) ---")
    
    # Move Price UP to 110 (10% Gain)
    ws_service.prices["OPT_TOKEN_123"] = 110.0
    
    # Run Cycle
    engine.process_instrument('NIFTY', datetime.now().replace(hour=10, minute=20))
    
    # Refresh Trade
    db.session.refresh(trade)
    logger.info(f"Trade TSL after price 110: {trade.trailing_sl}")
    # Original SL was 90 (set in mock). Strategy logic usually moves TSL to Cost at some point.
    
    # SCENARIO 3: Stop Loss Hit
    logger.info("\n--- SCENARIO 3: Price Crashes (SL Hit) ---")
    
    # Move Price DOWN to 80 (Below 90 SL)
    ws_service.prices["OPT_TOKEN_123"] = 80.0
    
    # Run Cycle
    engine.process_instrument('NIFTY', datetime.now().replace(hour=10, minute=30))
    
    # Check DB
    db.session.refresh(trade)
    if trade.status == 'CLOSED':
        logger.info(f"✅ Trade Closed Successfully: {trade.exit_reason} @ {trade.exit_price}")
    else:
        logger.error(f"❌ Trade Exit Failed! Status: {trade.status}")

    logger.info("\n🏁 Simulation Complete")

if __name__ == "__main__":
    run_simulation()
