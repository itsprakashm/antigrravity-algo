
import unittest
from unittest.mock import MagicMock, patch
from datetime import datetime, timedelta
import pandas as pd
import pytz
from candle_service import CandleService

class TestCandlePersistence(unittest.TestCase):
    def setUp(self):
        self.mock_history = MagicMock()
        self.mock_mysql = MagicMock()
        self.service = CandleService(self.mock_history, mysql_db=self.mock_mysql)
        self.symbol = "NIFTY"
        self.token = "12345"
        
        # Mock API response (Empty by default)
        self.mock_history.get_candles.return_value = pd.DataFrame()

    def test_startup_empty_db(self):
        """Case 1: Empty DB -> Should fetch full 5 days history"""
        self.mock_mysql.get_recent_candles.return_value = []
        
        # Mock API to return some data to avoid "No data" warning
        df = pd.DataFrame([
            {'date': datetime.now(), 'open': 100, 'high': 110, 'low': 90, 'close': 105, 'volume': 1000}
        ])
        df.set_index('date', inplace=False)
        self.mock_history.get_candles.return_value = df
        
        self.service.initialize_symbol(self.symbol, self.token)
        
        # Verify DB interaction
        self.mock_mysql.get_recent_candles.assert_called()
        
        # Verify API interaction: Should have called get_candles with ~5 days range
        self.mock_history.get_candles.assert_called()
        args, _ = self.mock_history.get_candles.call_args
        # args: token, exchange, interval, from_date, to_date
        from_date = args[3]
        to_date = args[4]
        days_diff = (to_date - from_date).days
        self.assertTrue(days_diff >= 4, f"Expected ~5 days fetch, got {days_diff}")

    def test_startup_gap_fill(self):
        """Case 2: DB has data up to 1 hour ago -> Should fetch 1 hour gap"""
        now = datetime.now(pytz.timezone('Asia/Kolkata'))
        one_hour_ago = now - timedelta(hours=1)
        
        # DB returns recent candles ending 1 hour ago
        # Ensure timestamp matches what the service expects (usually naive from DB)
        naive_one_hour_ago = one_hour_ago.replace(tzinfo=None)
        self.mock_mysql.get_recent_candles.return_value = [
            {'timestamp': naive_one_hour_ago, 'open': 100, 'close': 100, 'high': 100, 'low': 100, 'volume': 100}
        ]
        
        self.service.initialize_symbol(self.symbol, self.token)
        
        # Verify API called with gap START time ~ 1 hour ago
        args, _ = self.mock_history.get_candles.call_args_list[0] # 5m call
        from_date = args[3]
        
        # Service takes last_timestamp as from_date directly.
        # last_timestamp is naive.
        # So from_date is naive.
        # We compare with naive_one_hour_ago.
        diff = abs((from_date - naive_one_hour_ago).total_seconds())
        self.assertTrue(diff < 60, f"Expected gap fetch from {naive_one_hour_ago}, got {from_date}")

    def test_save_on_close(self):
        """Case 3: Real-time update -> Should save to DB on close"""
        # Init with some dummy data
        self.service.data[self.symbol] = {
            'token': self.token, 'exchange': 'NSE', 
            '5m': pd.DataFrame(), '15m': pd.DataFrame(),
            'running_5m': {
                'date': datetime.now(), 'open': 100, 'high': 100, 'low': 100, 'close': 100, 'volume': 0
            },
            'running_15m': None
        }
        
        # Trigger close by sending tick with time + 6 mins
        future_time = datetime.now(self.service.ist) + timedelta(minutes=6)
        self.service._close_candle = MagicMock(wraps=self.service._close_candle)
        
        # We need to bypass on_tick logic to test specific internal flow or just call _close_candle directly?
        # Let's call _close_candle directly as on_tick logic is time-dependent and harder to mock properly 
        # without refactoring 'datetime.now()' inside the class.
        
        candle_data = {
            'date': datetime.now(), 'open': 100, 'high': 105, 'low': 95, 'close': 102, 'volume': 500
        }
        self.service._close_candle(self.symbol, '5m', candle_data)
        
        # Verify DB store was called
        self.mock_mysql.store_candle.assert_called_with('5m', unittest.mock.ANY)

if __name__ == "__main__":
    unittest.main()
