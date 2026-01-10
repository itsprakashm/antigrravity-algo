"""
Risk Management Module
Handles position sizing, drawdown monitoring, and risk limits
"""

import logging
from datetime import datetime, date
from models import TradeInfo, db
from config import Config

logger = logging.getLogger(__name__)


class RiskManager:
    """
    Production-grade risk management for algo trading
    """
    
    def __init__(self):
        self.daily_peak_balance = None
        self.weekly_peak_balance = None
        self.monthly_peak_balance = None
        
    def calculate_position_size(self, account_balance, entry_price, sl_price, lot_size, risk_pct=1.0):
        """
        Dynamic position sizing based on risk percentage
        
        Args:
            account_balance: Total account balance
            entry_price: Entry price of option
            sl_price: Stop loss price
            lot_size: Lot size for the instrument
            risk_pct: Risk percentage per trade (default 1%)
            
        Returns:
            int: Number of lots to trade
        """
        try:
            # Calculate risk per unit
            risk_per_unit = abs(entry_price - sl_price)
            
            if risk_per_unit == 0:
                logger.warning("Risk per unit is zero, using default 1 lot")
                return lot_size
            
            # Maximum risk amount
            max_risk_amount = account_balance * (risk_pct / 100)
            
            # Calculate lots needed
            lots_needed = max_risk_amount / (risk_per_unit * lot_size)
            
            # Round down to whole lots
            final_lots = max(1, int(lots_needed))
            
            logger.info(f"Position Sizing: Risk={risk_pct}%, MaxRisk=₹{max_risk_amount:.2f}, Lots={final_lots}")
            
            return final_lots * lot_size
            
        except Exception as e:
            logger.error(f"Position sizing error: {e}")
            return lot_size  # Fallback to 1 lot
    
    def check_drawdown_limits(self, current_balance, initial_balance=None):
        """
        Monitor drawdown limits (daily, weekly, monthly)
        
        Args:
            current_balance: Current account balance
            initial_balance: Starting balance (optional)
            
        Returns:
            (bool, str): (can_trade, reason)
        """
        try:
            # Get today's trades
            today = datetime.now().date()
            today_trades = TradeInfo.query.filter(
                TradeInfo.date == today,
                TradeInfo.status == 'CLOSED'
            ).all()
            
            daily_pnl = sum([t.pnl or 0 for t in today_trades])
            
            # Daily drawdown check (3%)
            if initial_balance:
                daily_dd_pct = (daily_pnl / initial_balance) * 100
                
                if daily_dd_pct <= -3.0:
                    logger.critical(f"🛑 DAILY DRAWDOWN LIMIT: {daily_dd_pct:.2f}%")
                    return False, f"DAILY_DD_EXCEEDED_{daily_dd_pct:.2f}%"
            
            # Weekly drawdown check (7%)
            # TODO: Implement weekly tracking
            
            # Monthly drawdown check (15%)
            # TODO: Implement monthly tracking
            
            return True, "OK"
            
        except Exception as e:
            logger.error(f"Drawdown check error: {e}")
            return True, "ERROR"
    
    def check_max_loss_per_day(self):
        """
        Check if MAX_LOSS_PER_DAY limit is exceeded
        
        Returns:
            (bool, float, str): (can_trade, daily_pnl, reason)
        """
        try:
            today = datetime.now().date()
            today_closed_trades = TradeInfo.query.filter(
                TradeInfo.date == today,
                TradeInfo.status == 'CLOSED'
            ).all()
            
            daily_pnl = sum([t.pnl or 0 for t in today_closed_trades])
            
            if daily_pnl <= -Config.MAX_LOSS_PER_DAY:
                return False, daily_pnl, "MAX_LOSS_EXCEEDED"
            
            remaining_risk = Config.MAX_LOSS_PER_DAY + daily_pnl
            return True, daily_pnl, f"REMAINING_RISK_{remaining_risk:.2f}"
            
        except Exception as e:
            logger.error(f"Max loss check error: {e}")
            return True, 0, "ERROR"
    
    def calculate_transaction_costs(self, entry_price, exit_price, quantity):
        """
        Calculate realistic transaction costs for options trading
        
        Args:
            entry_price: Entry price
            exit_price: Exit price
            quantity: Quantity traded
            
        Returns:
            float: Total transaction cost
        """
        # Costs structure (realistic for Indian markets)
        COSTS = {
            'brokerage_per_order': 20,  # ₹20 flat per order
            'stt': 0.000625,  # 0.0625% on sell side (options)
            'exchange_charges': 0.00053,  # 0.053%
            'gst': 0.18,  # 18% on brokerage + charges
            'sebi': 0.000001,  # ₹10 per crore
            'stamp_duty': 0.00003  # 0.003% on buy side
        }
        
        try:
            # Turnover
            buy_value = entry_price * quantity
            sell_value = exit_price * quantity
            total_turnover = buy_value + sell_value
            
            # Brokerage (₹20 per order, 2 orders = entry + exit)
            brokerage = COSTS['brokerage_per_order'] * 2
            
            # STT (only on sell side for options)
            stt = sell_value * COSTS['stt']
            
            # Exchange charges
            exchange_charges = total_turnover * COSTS['exchange_charges']
            
            # SEBI charges
            sebi_charges = total_turnover * COSTS['sebi']
            
            # Stamp duty (only on buy side)
            stamp_duty = buy_value * COSTS['stamp_duty']
            
            # GST (on brokerage + exchange charges)
            gst = (brokerage + exchange_charges) * COSTS['gst']
            
            # Total cost
            total_cost = brokerage + stt + exchange_charges + sebi_charges + stamp_duty + gst
            
            logger.debug(f"Transaction costs: ₹{total_cost:.2f} (Brokerage: ₹{brokerage}, STT: ₹{stt:.2f}, Others: ₹{total_cost - brokerage - stt:.2f})")
            
            return total_cost
            
        except Exception as e:
            logger.error(f"Cost calculation error: {e}")
            return 50  # Conservative fallback estimate
    
    def adjust_pnl_for_costs(self, gross_pnl, entry_price, exit_price, quantity):
        """
        Adjust P&L for transaction costs
        
        Returns:
            float: Net P&L after costs
        """
        costs = self.calculate_transaction_costs(entry_price, exit_price, quantity)
        net_pnl = gross_pnl - costs
        
        logger.info(f"P&L Adjustment: Gross=₹{gross_pnl:.2f}, Costs=₹{costs:.2f}, Net=₹{net_pnl:.2f}")
        
        return net_pnl
