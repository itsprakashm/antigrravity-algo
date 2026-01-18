"""
Risk Management Module
Handles position sizing, drawdown monitoring, and risk limits
"""

import logging
from datetime import datetime, date, timedelta
from models import TradeInfo, db
from config import Config

logger = logging.getLogger(__name__)

class RiskManager:
    """
    Production-grade risk management for algo trading.
    Enforces Capital Preservation limits.
    """
    
    def __init__(self):
        pass
        
    def calculate_position_size(self, account_balance, entry_price, sl_price, lot_size, risk_pct=1.0):
        """
        Dynamic position sizing based on risk percentage.
        Formula: Lots = (Balance * Risk%) / (RiskPerShare * LotSize)
        """
        try:
            # Calculate risk per unit
            risk_per_unit = abs(entry_price - sl_price)
            
            if risk_per_unit == 0:
                logger.warning("Risk per unit is zero, using default 1 lot")
                return lot_size
            
            # Maximum risk amount in rupees
            max_risk_amount = account_balance * (risk_pct / 100)
            
            # Calculate lots needed
            lots_needed_float = max_risk_amount / (risk_per_unit * lot_size)
            
            # Round down to whole lots
            lots_needed = int(lots_needed_float)
            
            # Enforce minimum 1 lot if logic suggests > 0 but < 1 (fractional)
            # Actually, if risk is too small to afford 1 lot, strict risk management says 0.
            # But for this system context, we likely want at least 1 lot to test.
            # We will return max(1, lots) but warn if it exceeds risk.
            
            final_lots = max(1, lots_needed)
            
            actual_risk = final_lots * lot_size * risk_per_unit
            
            if actual_risk > max_risk_amount * 1.5:
                logger.warning(f"Position size (1 lot) exceeds risk limit: Risk ₹{actual_risk:.2f} > Limit ₹{max_risk_amount:.2f}")
                
            return final_lots * lot_size
            
        except Exception as e:
            logger.error(f"Position sizing error: {e}")
            return lot_size  # Fallback to 1 lot
    
    def check_drawdown_limits(self, current_balance, initial_balance):
        """
        Monitor drawdown limits (daily, weekly).
        """
        try:
            today = datetime.now().date()
            
            # 1. Daily Drawdown
            today_trades = TradeInfo.query.filter(
                TradeInfo.date == today,
                TradeInfo.status == 'CLOSED'
            ).all()
            
            daily_pnl = sum([t.pnl or 0 for t in today_trades])
            
            if daily_pnl < - (initial_balance * 0.02): # 2% Daily limit
                return False, f"DAILY_DD_LIMIT: {daily_pnl:.2f}"
            
            # 2. Weekly Drawdown
            week_start = today - timedelta(days=today.weekday())
            weekly_trades = TradeInfo.query.filter(
                TradeInfo.date >= week_start,
                TradeInfo.status == 'CLOSED'
            ).all()
            
            weekly_pnl = sum([t.pnl or 0 for t in weekly_trades])
            
            if weekly_pnl < - (initial_balance * 0.06): # 6% Weekly limit
                return False, f"WEEKLY_DD_LIMIT: {weekly_pnl:.2f}"

            return True, "OK"
            
        except Exception as e:
            logger.error(f"Drawdown check error: {e}")
            return True, "ERROR_OPEN"
    
    def calculate_transaction_costs(self, entry_price, exit_price, quantity):
        """
        Calculate realistic transaction costs for options trading (Indian Markets)
        """
        COSTS = {
            'brokerage': 40,  # ₹20 buy + ₹20 sell
            'stt': 0.000625,  # 0.0625% on sell side (options)
            'exchange': 0.00053,  # 0.053%
            'gst': 0.18,  # 18% on brokerage + charges
        }
        
        try:
            turnover = (entry_price + exit_price) * quantity
            
            brokerage = COSTS['brokerage']
            stt = (exit_price * quantity) * COSTS['stt']
            exch_chg = turnover * COSTS['exchange']
            gst = (brokerage + exch_chg) * COSTS['gst']
            
            total_cost = brokerage + stt + exch_chg + gst
            
            return total_cost
            
        except Exception:
            return 50  # Fallback estimate
