
import pandas as pd
from datetime import datetime
from strategy_engine import StrategyEngine
from data_loader import DataLoader
import logging
from risk_manager import RiskManager

logger = logging.getLogger(__name__)

class BacktestEngine:
    def __init__(self, angel_auth):
        self.loader = DataLoader(angel_auth)
        self.strategy = StrategyEngine()
        self.risk_manager = RiskManager()
        self.results = []
        self.detailed_log = []  # Store detailed execution logs
        
    def run_daily_backtest(self, symbol, token, start_date, end_date, exchange='NFO'):
        """
        Run backtest day by day.
        Token passed here MUST be the FUTURES token for accurate signal generation.
        """
        self.detailed_log = []  # Reset log for new backtest
        dates = pd.date_range(start=start_date, end=end_date, freq='B') # Business days
        all_trades = []
        
        self.detailed_log.append({
            'event': 'backtest_started',
            'symbol': symbol,
            'token': token,
            'exchange': exchange,
            'start_date': start_date,
            'end_date': end_date,
            'total_days': len(dates)
        })
        
        for dt in dates:
            date_str = dt.strftime('%Y-%m-%d')
            logger.info(f"Backtesting {date_str}...")
            
            day_log = {
                'date': date_str,
                'events': []
            }
            
            # Fetch 5m Data (Futures)
            df_5m = self.loader.fetch_historical_intraday(token, date_str, exchange=exchange)
            
            if df_5m.empty:
                day_log['events'].append({
                    'event': 'no_data',
                    'message': f'No historical data available for {date_str}'
                })
                self.detailed_log.append(day_log)
                continue
            
            # Simulate 15m Data
            df_15m = df_5m.resample('15min').agg({
                'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
            }).dropna()
            
            # Indicators
            df_5m = self.strategy.calculate_indicators(df_5m)
            df_15m = self.strategy.calculate_indicators(df_15m)
            
            trades = self._process_intraday(df_5m, df_15m, symbol, date_str, day_log)
            all_trades.extend(trades)
            
            self.detailed_log.append(day_log)
            
        return all_trades

    def _process_intraday(self, df_5m, df_15m, symbol, date_str, day_log=None):
        trades = []
        position = None 
        
        if day_log is None:
            day_log = {'events': []}
        
        # Helper to get expiry for the backtest date
        from token_manager import get_option_token
        from config import Config
        from datetime import datetime, timedelta
        
        # Simple Expiry Helper: Find next Thursday (or Wed/Thu based on logic)?
        # For simplicity, let's assume standard weekly expiry logic or just use `get_option_token` 
        # which needs an expiry date. Getting historical expiry is complex without a calendar.
        # Fallback: Approximate expiry = date + (3 - weekday) % 7? No, NIFTY is Thurs.
        # Strict rule: Use data loader to verify?
        # Constraint: "Do not invent new APIs".
        # We will iterate 5m candles for ENTRY.
        
        i = 50
        while i < len(df_5m):
            candle = df_5m.iloc[i]
            timestamp = candle.name
            current_close = candle['close'] # Futures Price
            
            # Skip if position exists (we handle position iteration internally once entered)
            if position:
                i += 1
                continue
                
            # 1. TIME FILTER: 09:30 - 14:30
            current_time = timestamp.time()
            if current_time < datetime.strptime("09:30", "%H:%M").time():
                i+=1; continue
            if current_time > datetime.strptime("14:30", "%H:%M").time():
                i+=1; continue

            # 2. ENTRY CHECK
            relevant_15m = df_15m[df_15m.index <= timestamp]
            signal, logic_reasons = self.strategy.check_entry_signal(df_5m.iloc[:i+1], relevant_15m, symbol)
            
            # Log signal check (every 10 candles now for more detail on why it failed)
            if i % 10 == 0:  
                day_log['events'].append({
                    'time': str(timestamp),
                    'event': 'signal_check',
                    'price': float(current_close),
                    'logic_status': logic_reasons,
                    'signal': signal
                })
            
            if signal:
                day_log['events'].append({
                    'time': str(timestamp),
                    'event': 'signal_generated',
                    'signal': signal,
                    'price': float(current_close),
                    'candle_data': {
                        'open': float(candle['open']),
                        'high': float(candle['high']),
                        'low': float(candle['low']),
                        'close': float(candle['close']),
                        'volume': int(candle['volume']),
                        'rsi': float(candle['rsi']) if 'rsi' in candle else None,
                        'atr': float(candle['atr']) if 'atr' in candle else None
                    }
                })
                
                # 3. SELECT OPTION & FETCH DATA
                logger.warning(f"Simulating Option Trade at {timestamp}. Note: Historical Option Data requires explicit token knowledge.")
                
                # Calculate ATM Strike
                strike_step = Config.INSTRUMENTS[symbol]['strike_step']
                atm_strike = self.strategy.get_atm_strike(current_close, strike_step)
                
                # Determine option type based on signal
                option_type = 'CE' if signal == 'BUY' else 'PE'
                
                # Generate trading symbol (e.g., NIFTY26300CE)
                # Format: SYMBOL + STRIKE + CE/PE
                trading_symbol = f"{symbol}{int(atm_strike)}{option_type}"
                
                # Mock Entry for Flow Compliance (using Futures * 0.5 Delta)
                entry_price_fut = current_close
                est_opt_price = entry_price_fut * 0.05 # Rough Premium approx
                
                position = {
                    'instrument_type': 'OPTION',  # CRITICAL: Mark as options trade
                    'side': signal,
                    'entry': est_opt_price,
                    'sl': est_opt_price * 0.90,  # 10% SL
                    'target': est_opt_price * 1.20,  # 20% target (2R)
                    'trailing_sl': est_opt_price * 0.90,
                    'quantity': 50,
                    'entry_time': timestamp,
                    'strike': atm_strike,
                    'option_type': option_type,
                    'trading_symbol': trading_symbol,
                    'breakeven_triggered': False
                }
                
                day_log['events'].append({
                    'time': str(timestamp),
                    'event': 'position_opened',
                    'position': {
                        'side': signal,
                        'trading_symbol': trading_symbol,
                        'strike': float(atm_strike),
                        'option_type': option_type,
                        'entry_price': est_opt_price,
                        'futures_price': float(entry_price_fut),
                        'sl': est_opt_price * 0.90,
                        'quantity': 50
                    }
                })
                
                # 4. SIMULATE EXIT (Iterate 3m steps forward)
                curr_idx_time = timestamp
                trade_closed = False
                
                j = i + 1
                while j < len(df_5m):
                    future_candle = df_5m.iloc[j]
                    future_close = future_candle['close']
                    future_time = future_candle.name
                    
                    # Estimate Option Price Movement: (Fut_Change * Delta 0.5)
                    fut_change = future_close - entry_price_fut
                    if signal == 'SELL': fut_change = -fut_change
                    
                    est_current_opt = est_opt_price + (fut_change * 0.5)
                    
                    # Update Trailing
                    new_sl = self.strategy.update_trailing_sl(position, est_current_opt)
                    if new_sl: position['trailing_sl'] = new_sl
                    
                    should_exit, exit_level, last_price, reason = self.strategy.check_exit_condition(
                        position, est_current_opt, future_time
                    )
                    
                    if should_exit:
                         # Use exit_level if available, else last_price
                         fill_price = exit_level if exit_level is not None else last_price
                         
                         # === APPLY SLIPPAGE ===
                         # Buy at Ask (+0.2%), Sell at Bid (-0.2%)
                         # Strategy is Options Buying
                         entry_price_slipped = position['entry'] * 1.0020
                         exit_price_slipped = fill_price * 0.9980
                         qty = position['quantity']
                         
                         gross_pnl = (exit_price_slipped - entry_price_slipped) * qty
                         
                         # === DEDUCT TRANSACTION COSTS ===
                         costs = self.risk_manager.calculate_transaction_costs(
                             entry_price_slipped, exit_price_slipped, qty
                         )
                         
                         pnl = gross_pnl - costs
                         
                         logger.info(f"Backtest Trade: Gross=₹{gross_pnl:.2f}, Costs=₹{costs:.2f}, Net=₹{pnl:.2f}")

                         
                         day_log['events'].append({
                             'time': str(future_time),
                             'event': 'position_closed',
                             'trading_symbol': position.get('trading_symbol', 'N/A'),
                             'strike': position.get('strike', 0),
                             'option_type': position.get('option_type', 'N/A'),
                             'entry_price': entry_price_slipped,
                             'exit_price': exit_price_slipped,
                             'exit_reason': reason,
                             'pnl': pnl,
                             'candle_data': {
                                 'open': float(future_candle['open']),
                                 'high': float(future_candle['high']),
                                 'low': float(future_candle['low']),
                                 'close': float(future_candle['close'])
                             }
                         })
                         
                         trades.append({
                            'date': date_str, 'time': timestamp, 'symbol': symbol, 'side': position['side'],
                            'trading_symbol': position.get('trading_symbol', 'N/A'),
                            'strike': position.get('strike', 0),
                            'option_type': position.get('option_type', 'N/A'),
                            'entry': position['entry'], 'exit': exit_price, 'pnl': pnl, 'reason': reason
                         })
                         trade_closed = True
                         i = j # Advance main loop
                         break
                    
                    j += 1
                
                if not trade_closed:
                    # EOD Close
                    pnl = (position['trailing_sl'] - position['entry']) * position['quantity'] # Closed at SL or Last
                    
                    day_log['events'].append({
                        'event': 'position_closed_eod',
                        'trading_symbol': position.get('trading_symbol', 'N/A'),
                        'strike': position.get('strike', 0),
                        'option_type': position.get('option_type', 'N/A'),
                        'entry_price': position['entry'],
                        'exit_price': position['trailing_sl'],
                        'pnl': pnl
                    })
                    
                    trades.append({
                        'date': date_str, 'time': timestamp, 'symbol': symbol, 'side': position['side'],
                        'trading_symbol': position.get('trading_symbol', 'N/A'),
                        'strike': position.get('strike', 0),
                        'option_type': position.get('option_type', 'N/A'),
                        'entry': position['entry'], 'exit': position['trailing_sl'], 'pnl': pnl, 'reason': "EOD"
                    })
                    i = j
                
                position = None # Reset
                
            i += 1
                        
        return trades
