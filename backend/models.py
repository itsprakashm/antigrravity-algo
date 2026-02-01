
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

class TradeInfo(db.Model):
    __tablename__ = 'trades'
    
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, default=lambda: datetime.now().date())
    timestamp = db.Column(db.DateTime, default=datetime.now)
    entry_time = db.Column(db.DateTime)
    exit_time = db.Column(db.DateTime)
    
    symbol = db.Column(db.String(20), nullable=False) # NIFTY, BANKNIFTY
    instrument_token = db.Column(db.String(20)) # Option token
    order_id = db.Column(db.String(50)) # Broker Order ID
    trading_symbol = db.Column(db.String(50)) # NIFTY02JAN25000CE
    
    side = db.Column(db.String(4), nullable=False) # BUY / SELL (actual order action - always BUY for options)
    strategy_direction = db.Column(db.String(4))  # BUY (bullish/CE) or SELL (bearish/PE) - market direction signal
    order_type = db.Column(db.String(10), default='MARKET')
    product_type = db.Column(db.String(10), default='INTRADAY')
    
    entry_price = db.Column(db.Float)
    exit_price = db.Column(db.Float)
    quantity = db.Column(db.Integer)
    
    stop_loss = db.Column(db.Float)
    target = db.Column(db.Float)
    trailing_sl = db.Column(db.Float)
    breakeven_triggered = db.Column(db.Boolean, default=False)  # 1R breakeven flag
    
    pnl = db.Column(db.Float)
    status = db.Column(db.String(20)) # OPEN, CLOSED, REJECTED
    
    entry_reason = db.Column(db.String(200))
    exit_reason = db.Column(db.String(200)) # SL_HIT, TARGET_HIT, TRAILING_SL_HIT, TIME_EXIT
    
    is_paper = db.Column(db.Boolean, default=True)
    
    # Performance optimization: composite index for frequently queried columns
    __table_args__ = (
        db.Index('idx_active_trades', 'symbol', 'date', 'status', 'is_paper'),
    )

class DailyStats(db.Model):
    __tablename__ = 'daily_stats'
    date = db.Column(db.Date, primary_key=True)
    total_trades = db.Column(db.Integer, default=0)
    total_pnl = db.Column(db.Float, default=0.0)
    max_drawdown = db.Column(db.Float, default=0.0)

class InstrumentMaster(db.Model):
    __tablename__ = 'instrument_master'
    token = db.Column(db.String(50), primary_key=True)
    symbol = db.Column(db.String(50)) # NIFTY, BANKNIFTY
    name = db.Column(db.String(50)) # NIFTY 24000 CE
    expiry = db.Column(db.Date)
    strike = db.Column(db.Float)
    instrument_type = db.Column(db.String(10)) # CE, PE, FUT
    lot_size = db.Column(db.Integer)
    exchange = db.Column(db.String(10))
    
    # We add an index for faster lookup during strategy execution
    __table_args__ = (
        db.Index('idx_symbol_expiry_strike', 'symbol', 'expiry', 'strike'),
    )
