
import logging
import uuid
import time
from datetime import datetime
from models import db, TradeInfo
from config import Config
from notifications import send_telegram_message, notify_order_filled

logger = logging.getLogger(__name__)

class ExecutionManager:
    """
    Handles all Order Execution with Angel One.
    Supports PAPER and LIVE modes.
    """
    def __init__(self, angel_auth):
        self.angel_auth = angel_auth 
        self.is_paper = True 

    def set_mode(self, mode):
        self.is_paper = (mode == 'PAPER')
        logger.info(f"Execution Mode set to: {mode}")

    def _execute_order_raw(self, symbol, token, side, quantity, price=0, product='INTRADAY'):
        """
        Internal method to place order with Angel One API.
        Returns: (order_id, fill_price, status)
        """
        if self.is_paper:
            order_id = f"PAPER_{str(uuid.uuid4())[:8]}"
            return order_id, price if price > 0 else 0, 'COMPLETE'

        try:
            smart_api = self.angel_auth.get_instance()
            if not smart_api:
                return None, 0, 'FAILED_NO_AUTH'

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
            
            logger.info(f"📤 Placing Order: {side} {symbol} Qty={quantity}")
            response = smart_api.placeOrder(orderparams)
            
            if response and 'data' in response and 'orderid' in response['data']:
                order_id = response['data']['orderid']
                
                # Poll for status
                fill_price = price
                status = 'OPEN'
                for _ in range(10): # 5 seconds max
                    time.sleep(0.5)
                    try:
                        book = smart_api.orderBook()
                        if book and 'data' in book:
                            my_order = next((o for o in book['data'] if o.get('orderid') == order_id), None)
                            if my_order:
                                status = my_order.get('status', 'OPEN').upper()
                                if status == 'COMPLETE':
                                    fill_price = float(my_order.get('averageprice', price))
                                    return order_id, fill_price, status
                                elif status == 'REJECTED':
                                    logger.error(f"Order Rejected: {my_order.get('text')}")
                                    return order_id, 0, status
                    except Exception as poll_ex:
                        logger.warning(f"Polling error: {poll_ex}")
                
                return order_id, fill_price, status
            else:
                logger.error(f"Order Placement Failed: {response}")
                return None, 0, 'FAILED'
        except Exception as e:
            logger.error(f"Raw Order Exception: {e}")
            return None, 0, 'ERROR'

    def place_order(self, symbol, token, side, quantity, price=0, product='INTRADAY'):
        """
        Entry Order Placement. Creates DB Record.
        """
        order_id, fill_price, status = self._execute_order_raw(symbol, token, side, quantity, price, product)
        
        if status in ['COMPLETE', 'OPEN']:
            try:
                # Extract base symbol
                base_symbol = 'NIFTY'
                if 'BANK' in symbol: base_symbol = 'BANKNIFTY'
                
                new_trade = TradeInfo(
                    symbol=base_symbol,
                    instrument_token=token,
                    trading_symbol=symbol,
                    side=side,
                    quantity=quantity,
                    entry_price=fill_price,
                    status='OPEN' if status == 'COMPLETE' else 'PENDING',
                    is_paper=self.is_paper,
                    entry_time=datetime.now() # Explicitly set time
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
        Exit Order Placement. Updates DB Record.
        Arguments matches LiveEngine call: (trade_id, exit_price, reason)
        """
        try:
            trade = TradeInfo.query.get(trade_id)
            if not trade or trade.status != 'OPEN':
                logger.warning(f"Trade {trade_id} not eligible for closing.")
                return False
                
            # For Options Buying, Exit is always SELL
            exit_side = 'SELL'
            
            # Use 0 for Market Order in Live, exit_price for Paper
            limit_price = 0 if not self.is_paper else exit_price
            
            order_id, fill_price, status = self._execute_order_raw(
                trade.trading_symbol, trade.instrument_token, exit_side, trade.quantity, limit_price
            )
            
            if status == 'COMPLETE':
                trade.exit_price = fill_price
                trade.exit_reason = reason
                trade.status = 'CLOSED'
                trade.exit_time = datetime.now()
                
                # PnL only valid if both prices exist
                if trade.entry_price and trade.exit_price:
                    trade.pnl = (trade.exit_price - trade.entry_price) * trade.quantity
                
                db.session.commit()
                notify_order_filled(trade.trading_symbol, exit_side, trade.quantity, trade.exit_price, "CLOSED")
                return True
            else:
                logger.error(f"Falied to close trade {trade_id}. Status: {status}")
                return False
                
        except Exception as e:
            logger.error(f"Close Position Exception: {e}", exc_info=True)
            return False
