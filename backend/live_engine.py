import time
import logging
import requests
from datetime import datetime, timedelta
import pandas as pd
from models import db, InstrumentMaster, TradeInfo
from config import Config
from notifications import send_telegram_message
from websocket_ticker import TICKER_STATUS
from token_manager import get_current_futures_token, get_option_token

logger = logging.getLogger(__name__)

class LiveTradingEngine:
    def __init__(self, app, angel_auth, strategy_engine, execution_manager, data_loader):
        self.app = app
        self.auth = angel_auth
        self.strategy = strategy_engine
        self.execution = execution_manager
        self.loader = data_loader
        self.running = False
        self.last_signal_check = {} # { 'NIFTY': datetime }
        
        # Initialize default state for both instruments
        self.signals = {}
        for loop_sym in ['NIFTY', 'BANKNIFTY']:
            self.signals[loop_sym] = {
                'direction': 'NONE',
                'source': 'Supertrend + RSI + Volume',
                'timestamp': None,
                'details': {},
                'targets': {'current': 0, 'pivot': 0, 'r1': 0, 's1': 0, 'r2': 0, 's2': 0}
            }
        
    def get_signal_state(self):
        return self.signals

    def start(self):
        self.running = True
        logger.info("🚀 Live Trading Engine Started")
        while self.running:
            try:
                self.run_cycle()
            except Exception as e:
                logger.error(f"Critical Live Cycle Error: {e}", exc_info=True)
            time.sleep(1) # High frequency (1s) for monitoring exits

    def stop(self):
        self.running = False
        
    def run_cycle(self):
        now = datetime.now()
        current_time = now.time()
        
        # 1. TIME CHECK (9:15 - 15:30)
        start_time = datetime.strptime("09:15", "%H:%M").time()
        end_time = datetime.strptime("15:30", "%H:%M").time()
        
        if current_time < start_time or current_time > end_time:
            # Check for non-trading hours processing if needed (e.g. data cleanup)
            pass 
            # We continue to allow Dashboard Updates even if market is closed

        # 2. Iterate Configured Instruments
        instruments = ['NIFTY', 'BANKNIFTY'] 
        
        for symbol in instruments:
            self.process_instrument(symbol, now)
            
    def process_instrument(self, symbol, now):
        try:
            with self.app.app_context():
                # --- POSITION MONITORING (FAST) ---
                current_trade = TradeInfo.query.filter(
                    TradeInfo.symbol == symbol,
                    TradeInfo.date == now.date(),
                    TradeInfo.status == 'OPEN'
                ).first()
                
                if current_trade:
                    self.handle_open_trade(current_trade, symbol, now)
                
                # --- SIGNAL CHECK (SLOW - Every 1 Min or on New Candle) ---
                last_check = self.last_signal_check.get(symbol)
                # Check every minute
                if not last_check or (now - last_check).total_seconds() >= 60:
                    if not current_trade: # Only check entries if no open trade
                        self.handle_signal_check(symbol, now)
                    self.last_signal_check[symbol] = now
                    
        except Exception as e:
            logger.error(f"Process {symbol} Error: {e}")

    def handle_open_trade(self, trade, symbol, now):
        """
        High frequency exit monitoring
        """
        # Get Current LTP from WebSocket or API
        opt_token = trade.instrument_token
        current_opt_price = self.get_ltp(opt_token, trade.trading_symbol)
        
        if current_opt_price <= 0:
            return

        # 1. Update Trailing SL
        position = {
            'side': trade.side,
            'entry': trade.entry_price,
            'sl': trade.stop_loss if trade.stop_loss else 0,
            'target': trade.target if trade.target else 0,
            'trailing_sl': trade.trailing_sl
        }
        
        new_sl = self.strategy.update_trailing_sl(position, current_opt_price)
        if new_sl and new_sl != trade.trailing_sl:
            trade.trailing_sl = new_sl
            db.session.commit()
            position['trailing_sl'] = new_sl 

        # 2. Check Exit Condition
        should_exit, exit_price, reason = self.strategy.check_exit_condition(
            position, current_opt_price, now
        )
        
        if should_exit:
            logger.info(f"🚨 EXIT SIGNAL ({symbol}): {reason} at {current_opt_price}")
            if self.execution.close_position(trade.id, current_opt_price, reason):
                # Telegram Notification with Price
                msg = (f"🔴 *EXIT SIGNAL* ({symbol})\n"
                       f"Symbol: `{trade.trading_symbol}`\n"
                       f"Exit Price: ₹{current_opt_price}\n"
                       f"Reason: {reason}\n"
                       f"Time: {now.strftime('%H:%M:%S')}")
                send_telegram_message(msg)

    def handle_signal_check(self, symbol, now):
        """
        Periodic Signal Generation
        """
        # Time Filter (No entry after 14:30)
        # We allow data fetching, but will block ENTRY later
        trading_allowed = True
        if now.time() > datetime.strptime("14:30", "%H:%M").time():
            trading_allowed = False
        
        logger.info(f"DEBUG: Checking Signal/Data for {symbol} (Trading: {trading_allowed})")

        # Fetch Recent Data for FUTURES
        fut_token, fut_inst = get_current_futures_token(symbol, now.date())
        if not fut_token:
            logger.warning(f"No Futures Token found for {symbol}")
            return

        from_date = (now - timedelta(days=5)).strftime('%Y-%m-%d %H:%M')
        to_date = now.strftime('%Y-%m-%d %H:%M')
        
        val = self.auth.get_instance().getCandleData({
            "exchange": fut_inst.exchange,
            "symboltoken": fut_token,
            "interval": "FIVE_MINUTE",
            "fromdate": from_date,
            "todate": to_date
        })
        
        if not val or not val.get('data'):
            logger.warning(f"No Live Data for {symbol} Futures")
            return
            
        df_5m = pd.DataFrame(val['data'], columns=['date', 'open', 'high', 'low', 'close', 'volume'])
        df_5m['date'] = pd.to_datetime(df_5m['date'])
        df_5m.set_index('date', inplace=True)
        
        df_15m = df_5m.resample('15min').agg({
            'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
        }).dropna()
        
        # Indicators
        df_5m = self.strategy.calculate_indicators(df_5m)
        df_15m = self.strategy.calculate_indicators(df_15m)
        
        current_futures_price = df_5m['close'].iloc[-1]
        
        # Signal Generation
        signal, reasons = self.strategy.check_entry_signal(df_5m, df_15m, symbol)
        
        # UPDATE CURRENT SIGNAL STATE (for Dashboard)
        if not signal:
             # Capture why it failed (most likely condition)
             # Logic to extract failures from reasons dict if needed
             pass


        # PIPELINE: PIVOT POINTS (Real Support/Resistance)
        # Fetch Daily Data for Pivot Calculation
        try:
            daily_val = self.auth.get_instance().getCandleData({
                "exchange": fut_inst.exchange,
                "symboltoken": fut_token,
                "interval": "ONE_DAY",
                "fromdate": (now - timedelta(days=5)).strftime('%Y-%m-%d %H:%M'),
                "todate": now.strftime('%Y-%m-%d %H:%M')
            })
            
            pivots = {'pp': 0, 'r1': 0, 's1': 0, 'r2': 0, 's2': 0}
            if daily_val and daily_val.get('data'):
                # Get previous day candle (last completed candle)
                df_daily = pd.DataFrame(daily_val['data'], columns=['date', 'open', 'high', 'low', 'close', 'volume'])
                # Last candle in valid data is likely "today" if market is open, so we take -2 or check dates
                # But typically D-1 is the second to last if today's candle exists
                previous_candle = df_daily.iloc[-2] if len(df_daily) > 1 else df_daily.iloc[-1]
                
                pivots = self.strategy.calculate_pivot_points(
                    previous_candle['high'], 
                    previous_candle['low'], 
                    previous_candle['close']
                )
        except Exception as e:
            logger.error(f"Pivot Fetch Error: {e}")
            pivots = {'pp': 0, 'r1': 0, 's1': 0, 'r2': 0, 's2': 0}

        
        
        # Calculate Trade Recommendation (What to buy?) - ALWAYS CALCULATE (WATCH MODE)
        recommendation = None
        try:
            # Determine SENTIMENT for Watchlist (If no signal, default based on Trend or just ATM Call)
            # Default to Call (CE) for Watchlist if neutral, or based on 15m trend
            watch_bias = 'CE'
            if reasons.get('trend_alignment', {}).get('15m') == 'BEAR':
                watch_bias = 'PE'
            
            # Use SIGNAL direction if available, else usage Watch Bias
            trade_direction = signal if signal else ('SELL' if watch_bias == 'PE' else 'BUY')
            
            # Select Strike (ATM)
            strike = self.strategy.get_atm_strike(current_futures_price, Config.INSTRUMENTS[symbol]['strike_step'])
            opt_type = 'CE' if trade_direction == 'BUY' else 'PE'
            expiry = self.get_current_expiry(symbol, now.date())
            
            # Determine Guidance Message (Hinglish)
            guidance_msg = []
            
            # Trend Check
            trend_status = reasons.get('trend_alignment', {}).get('15m')
            if trend_status == 'BULL':
                guidance_msg.append("Trend Bullish hai.")
            elif trend_status == 'BEAR':
                guidance_msg.append("Trend Bearish hai.")
            else:
                guidance_msg.append("Trend Clear nahi hai.")

            # RSI Check
            rsi_data = reasons.get('rsi_filter', {}).get('rsi')
            rsi_val = float(rsi_data) if rsi_data is not None else 50.0
            
            if rsi_val > 60:
                guidance_msg.append(f"Momentum Strong hai ({rsi_val:.1f} > 60).")
            elif rsi_val < 40:
                guidance_msg.append(f"Momentum Weak hai ({rsi_val:.1f} < 40).")
            else:
                guidance_msg.append(f"Momentum Flat hai ({rsi_val:.1f}).")

            # Final Advice
            if signal:
                final_advice = "✅ Setup Clear hai. Trade le sakte ho!"
            elif trend_status == 'BULL' and rsi_val < 60:
                final_advice = "⏳ Trend Bullish hai par Momentum missing hai. Wait for RSI > 60."
            elif trend_status == 'BULL' and reasons.get('volume_expansion', {}).get('status') == 'FAIL':
                final_advice = "⚠️ Trend sahi hai par Volume kam hai. Trap ho sakta hai."
            elif trend_status == 'BEAR' and rsi_val > 40:
                final_advice = "⏳ Trend Bearish hai par Selling Momentum slow hai. Wait for RSI < 40."
            else:
                final_advice = "✋ Market confused hai. Abhi wait karna behtar hai."

            recommendation = {
                'instrument': f"{symbol} {expiry} {strike} {opt_type}",
                'strike': strike,
                'type': opt_type,
                'expiry': expiry,
                'action': 'BUY' if signal else 'WATCH', # New Field
                'entry_price': 'CMP', # Will be refined in frontend
                'signal_price': current_futures_price,
                'guidance': " ".join(guidance_msg) + " " + final_advice
            }
        except Exception as e:
            logger.error(f"Recommendation Error: {e}")

        self.signals[symbol] = {
            'direction': signal if signal else 'NONE',
            'source': 'Supertrend + RSI + Volume',
            'timestamp': now.strftime("%H:%M:%S"),
            'details': reasons,
            'recommendation': recommendation,
            'targets': {
                'current': current_futures_price,
                'pivot': pivots['pp'],
                'r1': pivots['r1'],
                's1': pivots['s1'],
                'r2': pivots['r2'],
                's2': pivots['s2']
            }
        }
        
        # Risk Check: Max Trades Per Day
        daily_trades = TradeInfo.query.filter(
            TradeInfo.date == now.date(),
            TradeInfo.symbol == symbol
        ).count()
        
        if not trading_allowed:
             return

        if daily_trades >= Config.MAX_TRADES_PER_DAY:
            return
        
        if signal:
            logger.info(f"✅ SIGNAL FOUND: {signal} for {symbol} at {current_futures_price}")
            
            # Use pre-calculated values if available
            strike = recommendation['strike'] if recommendation else self.strategy.get_atm_strike(current_futures_price, Config.INSTRUMENTS[symbol]['strike_step'])
            opt_type = 'CE' if signal == 'BUY' else 'PE'
            expiry = recommendation['expiry'] if recommendation else self.get_current_expiry(symbol, now.date())
            
            token, instrument = get_option_token(symbol, expiry, strike, opt_type)
            
            if token and instrument:
                # GREEKS FILTER (Live Only)
                if not self.execution.is_paper:
                    delta = self.get_option_delta(symbol, expiry)
                    if not self.strategy.check_greeks(delta):
                        logger.info(f"⚠️ Greeks Filter Failed. Delta: {delta}")
                        return

                opt_ltp = self.get_ltp(token, instrument.name)
                if opt_ltp <= 0:
                    logger.warning("Could not fetch Option LTP. Skipping.")
                    return
                    
                entry_price = opt_ltp
                qty = instrument.lot_size
                
                trade = self.execution.place_order(
                    symbol=instrument.name, token=token, side='BUY', 
                    quantity=qty, price=entry_price 
                )
                
                if trade:
                    # SL: 10%
                    trade.stop_loss = entry_price * 0.90
                    trade.entry_reason = f"FUT {current_futures_price} | {reasons}"
                    db.session.commit()
                    
                    # Detailed Telegram Notification
                    # Extract key params from reasons if available or just dump
                    
                    rsi_val = reasons.get('rsi_filter', {}).get('rsi', 'N/A')
                    trend_status = reasons.get('trend_alignment', {}).get('status', 'N/A')
                    vol_status = reasons.get('volume_expansion', {}).get('status', 'N/A')
                    
                    msg = (f"🟢 *ENTRY SIGNAL* ({symbol})\n"
                           f"Strategy: Supertrend + RSI + Volume\n"
                           f"Signal: *{signal}*\n"
                           f"Symbol: `{instrument.name}`\n"
                           f"Price: ₹{entry_price}\n"
                           f"SL: ₹{trade.stop_loss:.2f}\n"
                           f"-----------------------\n"
                           f"Futures Price: {current_futures_price}\n"
                           f"RSI: {rsi_val}\n"
                           f"Trend: {trend_status}\n"
                           f"Volume: {vol_status}\n"
                           f"Time: {now.strftime('%H:%M:%S')}")
                    send_telegram_message(msg)
            else:
                logger.error("Token not found in InstrumentMaster")

    def get_option_delta(self, symbol, expiry_date):
        """
        Calls Angel One Option Greek API via AngelAuth.
        """
        try:
            # Format: 26SEP2025
            expiry_str = expiry_date.strftime("%d%b%Y").upper()
            res_data = self.auth.get_option_greeks(symbol, expiry_str)
            
            if res_data.get('status') and res_data.get('data'):
                # The data is a list of greeks. We need ATM or the one near our strike.
                # For now, return 0.5 as proxy until full selection logic is added.
                return 0.5 
        except Exception as e:
            logger.error(f"Error fetching option delta: {e}")
        return 0.5 # Default Pass

    def get_ltp(self, token, symbol, exchange='NFO'):
        try:
            res = self.auth.get_instance().ltpData(exchange, symbol, token)
            if res and 'data' in res:
                return res['data']['ltp']
        except Exception as e:
            logger.error(f"Error fetching LTP for {symbol} ({token}): {e}")
        return 0.0

    def get_current_expiry(self, symbol, current_date):
        with self.app.app_context():
            exp = db.session.query(InstrumentMaster.expiry).filter(
                InstrumentMaster.symbol == symbol,
                InstrumentMaster.expiry >= current_date
            ).order_by(InstrumentMaster.expiry).distinct().first()
            return exp[0] if exp else current_date
