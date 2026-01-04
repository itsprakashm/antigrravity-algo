
import logging
import uuid
import time
from datetime import datetime
from models import db, TradeInfo
from config import Config
from notifications import send_telegram_message, notify_order_filled

logger = logging.getLogger(__name__)

class ExecutionManager:
    def __init__(self, angel_auth):
        self.angel_auth = angel_auth 
        self.is_paper = True 

    def set_mode(self, mode):
        self.is_paper = (mode == 'PAPER')
        logger.info(f"Execution Mode set to: {mode}")

    def _execute_order_raw(self, symbol, token, side, quantity, price=0, product='INTRADAY'):
        """
        Internal method to place order with Angel One API and return result.
        Returns: (order_id, fill_price, status)
        """
        if self.is_paper:
            order_id = f"PAPER_{str(uuid.uuid4())[:8]}"
            # In paper mode, we assume fill at the 'price' passed (which should be LTP)
            return order_id, price, 'COMPLETE'

        try:
            smart_api = self.angel_auth.get_instance()
            orderparams = {
                "variety": "NORMAL",
                "tradingsymbol": symbol,
                "symboltoken": token,
                "transactiontype": side,
                "exchange": "NFO",
                "ordertype": "MARKET" if price == 0 else "LIMIT",
                "producttype": product,
                "duration": "DAY",
                "price": price,
                "squareoff": "0",
                "stoploss": "0",
                "quantity": str(quantity)
            }
            
            response = smart_api.placeOrder(orderparams)
            if response and 'data' in response and 'orderid' in response['data']:
                order_id = response['data']['orderid']
                
                # Poll for status
                fill_price = price
                status = 'OPEN'
                for _ in range(10): # 5 seconds max
                    time.sleep(0.5)
                    book = smart_api.orderBook()
                    if book and 'data' in book:
                        my_order = next((o for o in book['data'] if o['orderid'] == order_id), None)
                        if my_order:
                            status = my_order['status'].upper()
                            if status == 'COMPLETE':
                                fill_price = float(my_order.get('averageprice', price))
                                return order_id, fill_price, status
                            elif status == 'REJECTED':
                                logger.error(f"Order Rejected: {my_order.get('text')}")
                                return order_id, 0, status
                
                return order_id, fill_price, status
            else:
                logger.error(f"Order Placement Failed: {response}")
                return None, 0, 'FAILED'
        except Exception as e:
            logger.error(f"Raw Order Exception: {e}")
            return None, 0, 'ERROR'

    def place_order(self, symbol, token, side, quantity, price=0, product='INTRADAY'):
        """
        Legacy wrapper - creates a NEW TradeInfo record.
        Used for Entry.
        """
        order_id, fill_price, status = self._execute_order_raw(symbol, token, side, quantity, price, product)
        
        if status in ['COMPLETE', 'OPEN']:
            try:
                # Extract base symbol (NIFTY/BANKNIFTY) from trading symbol
                base_symbol = 'NIFTY' if 'NIFTY' in symbol else 'BANKNIFTY' if 'BANK' in symbol else symbol
                
                new_trade = TradeInfo(
                    symbol=base_symbol,
                    instrument_token=token,
                    trading_symbol=symbol,
                    side=side,
                    quantity=quantity,
                    entry_price=fill_price,
                    status='OPEN' if status == 'COMPLETE' else 'PENDING',
                    is_paper=self.is_paper
                )
                db.session.add(new_trade)
                db.session.commit()
                
                notify_order_filled(symbol, side, quantity, fill_price, status)
                return new_trade
            except Exception as e:
                logger.error(f"DB Record Error: {e}")
                return None
        return None

    def close_position(self, trade_id, exit_price, reason):
        """
        Closes an existing trade, executes exit order, and updates record.
        """
        trade = TradeInfo.query.get(trade_id)
        if not trade or trade.status != 'OPEN':
            logger.warning(f"Trade {trade_id} not found or already closed")
            return False
            
        # Execute Exit Order
        exit_side = 'SELL' if trade.side == 'BUY' else 'BUY'
        # For live, we use MARKET exit (price=0). For paper, we use the passed exit_price.
        order_price = 0 if not self.is_paper else exit_price
        
        order_id, fill_price, status = self._execute_order_raw(
            trade.trading_symbol, trade.instrument_token, exit_side, trade.quantity, order_price
        )
        
        if status == 'COMPLETE':
            trade.exit_price = fill_price if not self.is_paper else exit_price
            trade.exit_reason = reason
            trade.status = 'CLOSED'
            
            # Calculate PnL
            if trade.side == 'BUY':
                trade.pnl = (trade.exit_price - trade.entry_price) * trade.quantity
            else:
                trade.pnl = (trade.entry_price - trade.exit_price) * trade.quantity
                
            db.session.commit()
            notify_order_filled(trade.trading_symbol, exit_side, trade.quantity, trade.exit_price, "CLOSED")
            return True
        else:
            logger.error(f"Failed to close position: {status}")
            return False
