
import logging
import uuid
import time
from datetime import datetime
from models import db, TradeInfo
from config import Config

logger = logging.getLogger(__name__)

class ExecutionManager:
    """
    Handles all Order Execution with Angel One.
    Supports PAPER and LIVE modes.
    Responsibilities:
    1. Place Orders (Raw API)
    2. Manage DB State (TradeInfo)
    3. Return Success/Fail to Caller
    
    Strictly NO Notification logic here.
    """
    def __init__(self, angel_auth, risk_manager=None):
        self.angel_auth = angel_auth 
        self.is_paper = True
        self.risk_manager = risk_manager  # For transaction cost calculation 

    def set_mode(self, mode):
        self.is_paper = (mode == 'PAPER')
        logger.info(f"Execution Mode set to: {mode}")

    def _extract_order_id(self, response):
        """Handle SmartAPI variations: string order id or response dict."""
        if isinstance(response, str):
            return response

        if isinstance(response, dict):
            data = response.get('data')
            if isinstance(data, dict) and data.get('orderid'):
                return data.get('orderid')
            if response.get('orderid'):
                return response.get('orderid')

        return None

    def _execute_order_raw(self, symbol, token, side, quantity, price=0, product='INTRADAY'):
        """
        Internal method to place order with Angel One API.
        Returns: (order_id, fill_price, status)
        """
        if self.is_paper:
            # Add realistic slippage for paper trades (0.1-0.3%)
            import random
            slippage_pct = random.uniform(0.001, 0.003)  # 0.1-0.3%
            # Slippage works against us: higher price when buying, lower when selling
            slipped_price = price * (1 + slippage_pct) if side == 'BUY' else price * (1 - slippage_pct)
            order_id = f"PAPER_{str(uuid.uuid4())[:8]}"
            return order_id, slipped_price, 'COMPLETE'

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
            order_id = self._extract_order_id(response)

            if order_id:
                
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
                
                return order_id, fill_price, status.upper()
            else:
                logger.error(f"Order Placement Failed: {response}")
                return None, 0, 'FAILED'
        except Exception as e:
            logger.error(f"Raw Order Exception: {e}")
            return None, 0, 'API_ERROR'
    def check_order_status(self, order_id):
        """
        Check status of a specific order.
        Returns: status (str) or None
        """
        if self.is_paper:
            # Check actual trade status from DB for paper trades
            from models import TradeInfo
            trade = TradeInfo.query.filter_by(order_id=order_id).first()
            return trade.status.upper() if trade else 'COMPLETE'

        try:
            smart_api = self.angel_auth.get_instance()
            if not smart_api: return None
            
            # Using order book is inefficient but standard API doesn't have single order lookup usually?
            # Actually most APIs do. Angel One: individualOrderDetails? 
            # SmartConnect.individualOrderDetails(orderid) exists.
            
            resp = smart_api.individualOrderDetails(order_id)
            if resp and resp.get('status') and resp.get('data'):
                 return resp['data'].get('orderstatus') # e.g. 'complete', 'rejected', 'open'
                 
            # Fallback to Order Book scan
            book = smart_api.orderBook()
            if book and 'data' in book:
                my_order = next((o for o in book['data'] if o.get('orderid') == order_id), None)
                if my_order:
                    return my_order.get('status') # 'complete', 'rejected'
            
            return None
        except Exception as e:
            logger.error(f"Order Status Check Error: {e}")
            return None

    def place_order(self, symbol, token, side, quantity, price=0, product='INTRADAY'):
        """
        Entry Order Placement. Creates DB Record.
        Returns TradeInfo object ONLY if DB commit succeeds.
        """
        order_id, fill_price, status = self._execute_order_raw(symbol, token, side, quantity, price, product)
        
        status = (status or '').upper()
        if status in ['COMPLETE', 'OPEN']:
            try:
                # Extract base symbol
                base_symbol = 'NIFTY'
                if 'BANK' in symbol: base_symbol = 'BANKNIFTY'
                
                new_trade = TradeInfo(
                    symbol=base_symbol,
                    instrument_token=token,
                    order_id=order_id,
                    trading_symbol=symbol,
                    side=side,
                    quantity=quantity,
                    entry_price=fill_price,
                    status='OPEN' if status == 'COMPLETE' else 'PENDING',
                    is_paper=self.is_paper,
                    entry_time=datetime.now()
                )
                db.session.add(new_trade)
                db.session.commit()
                
                logger.info(f"✅ Trade Created in DB: ID {new_trade.id} | {symbol}")
                return new_trade
            except Exception as e:
                logger.error(f"DB Record Error: {e}")
                db.session.rollback()
                return None
        return None

    def close_position(self, trade_id, exit_price, reason):
        """
        Exit Order Placement. Updates DB Record.
        Returns Updated Trade object on success.
        """
        try:
            trade = TradeInfo.query.get(trade_id)
            if not trade or trade.status != 'OPEN':
                logger.warning(f"Trade {trade_id} not eligible for closing.")
                return None
                
            # For Options Buying, Exit is always SELL
            exit_side = 'SELL'
            
            # Use 0 for Market Order in Live, exit_price for Paper
            limit_price = 0 if not self.is_paper else exit_price
            
            order_id, fill_price, status = self._execute_order_raw(
                trade.trading_symbol, trade.instrument_token, exit_side, trade.quantity, limit_price
            )
            
            status = (status or '').upper()
            if status == 'COMPLETE':
                trade.exit_price = fill_price
                trade.exit_reason = reason
                trade.status = 'CLOSED'
                trade.exit_time = datetime.now()
                
                # PnL Calculation with Transaction Costs
                if trade.entry_price and trade.exit_price:
                    raw_pnl = (trade.exit_price - trade.entry_price) * trade.quantity
                    
                    # Apply transaction costs if risk_manager available
                    if self.risk_manager:
                        costs = self.risk_manager.calculate_transaction_costs(
                            trade.entry_price, trade.exit_price, trade.quantity
                        )
                        trade.pnl = raw_pnl - costs
                        logger.info(f"💰 PnL: Raw=₹{raw_pnl:.2f}, Costs=₹{costs:.2f}, Net=₹{trade.pnl:.2f}")
                    else:
                        trade.pnl = raw_pnl
                        logger.warning("⚠️ Transaction costs not applied (risk_manager not set)")
                
                db.session.commit()
                logger.info(f"✅ Trade Closed in DB: ID {trade.id} | PnL: {trade.pnl}")
                return trade
            else:
                logger.error(f"Failed to close trade {trade_id}. Status: {status}")
                return None
                
        except Exception as e:
            logger.error(f"Close Position Exception: {e}", exc_info=True)
            db.session.rollback() # Safety rollback
            return None
