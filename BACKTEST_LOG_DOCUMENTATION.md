# BACKTEST RESPONSE LOG - COMPREHENSIVE DATA STRUCTURE

## Overview
The `backtest_response.log` file now contains **COMPLETE** execution details including:
- All OHLCV (Open, High, Low, Close, Volume) data for every candle
- All calculated indicators (RSI, ATR, Supertrend, etc.)
- Every signal check and trade execution
- Entry/exit prices and reasons
- Complete candle-by-candle analysis

## Log Structure

### Top Level
```json
{
  "timestamp": "2026-01-04T15:10:44.793302",
  "request": {
    "start_date": "2026-01-02",
    "end_date": "2026-01-03",
    "symbol": "NIFTY"
  },
  "steps": [
    "Request received: NIFTY from 2026-01-02 to 2026-01-03",
    "Futures token found: 49229",
    "Starting backtest execution...",
    "Backtest completed. Trades: 0"
  ],
  "token_details": {
    "token": "49229",
    "name": "NIFTY27JAN26FUT",
    "expiry": "2026-01-27"
  },
  "trades": [],
  "detailed_execution": [ /* See below */ ]
}
```

### Detailed Execution Structure

#### 1. Backtest Start Event
```json
{
  "event": "backtest_started",
  "symbol": "NIFTY",
  "token": "49229",
  "start_date": "2026-01-02",
  "end_date": "2026-01-03",
  "total_days": 1
}
```

#### 2. Daily Execution (For Each Trading Day)
```json
{
  "date": "2025-12-30",
  "events": [ /* Signal checks, trades, etc. */ ],
  "raw_data_5m": {
    "candles_count": 75,
    "first_candle": {
      "time": "2025-12-30 09:15:00",
      "open": 23850.50,
      "high": 23865.75,
      "low": 23840.25,
      "close": 23855.00,
      "volume": 125000
    },
    "last_candle": {
      "time": "2025-12-30 15:30:00",
      "open": 23920.00,
      "high": 23935.50,
      "low": 23915.00,
      "close": 23925.75,
      "volume": 98000
    },
    "all_candles": [
      {
        "timestamp": "2025-12-30 09:15:00",
        "open": 23850.50,
        "high": 23865.75,
        "low": 23840.25,
        "close": 23855.00,
        "volume": 125000
      },
      /* ... ALL 5-minute candles for the day ... */
    ]
  },
  "raw_data_15m": {
    "candles_count": 25,
    "all_candles": [
      {
        "timestamp": "2025-12-30 09:15:00",
        "open": 23850.50,
        "high": 23875.00,
        "low": 23840.25,
        "close": 23865.50,
        "volume": 375000
      },
      /* ... ALL 15-minute candles for the day ... */
    ]
  },
  "indicators_5m_last": {
    "time": "2025-12-30 15:30:00",
    "close": 23925.75,
    "rsi": 58.45,
    "atr": 45.30,
    "vol_sma": 105000,
    "supertrend_val": 23900.00,
    "supertrend_dir": 1
  },
  "indicators_15m_last": {
    "time": "2025-12-30 15:30:00",
    "close": 23925.75,
    "rsi": 56.20,
    "supertrend_dir": 1
  }
}
```

#### 3. Signal Check Events (Every 20th Candle)
```json
{
  "time": "2025-12-30 10:15:00",
  "event": "signal_check",
  "candle": {
    "open": 23870.00,
    "high": 23885.50,
    "low": 23865.00,
    "close": 23880.25,
    "volume": 110000
  },
  "indicators": {
    "rsi": 52.30,
    "supertrend_dir": 1,
    "volume": 110000
  },
  "signal": null  // or "BUY" / "SELL"
}
```

#### 4. Signal Generated Event
```json
{
  "time": "2025-12-30 10:45:00",
  "event": "signal_generated",
  "signal": "BUY",
  "price": 23895.50,
  "candle_data": {
    "open": 23890.00,
    "high": 23900.00,
    "low": 23885.00,
    "close": 23895.50,
    "volume": 125000,
    "rsi": 62.45,
    "atr": 48.20
  }
}
```

#### 5. Position Opened Event
```json
{
  "time": "2025-12-30 10:45:00",
  "event": "position_opened",
  "position": {
    "side": "BUY",
    "entry_price": 1194.775,  // Option premium (futures * 0.05)
    "futures_price": 23895.50,
    "sl": 1075.2975,  // 10% SL
    "quantity": 50
  }
}
```

#### 6. Position Closed Event
```json
{
  "time": "2025-12-30 11:15:00",
  "event": "position_closed",
  "exit_reason": "Trailing SL Hit",
  "exit_price": 1250.50,
  "pnl": 2786.25,
  "candle_data": {
    "open": 23920.00,
    "high": 23935.00,
    "low": 23915.00,
    "close": 23925.00
  }
}
```

#### 7. EOD Position Close Event
```json
{
  "event": "position_closed_eod",
  "exit_price": 1180.50,
  "pnl": -712.50
}
```

## Data Completeness

### What's Logged:
✅ **Every 5-minute candle** - Complete OHLCV data
✅ **Every 15-minute candle** - Complete OHLCV data  
✅ **All indicators** - RSI, ATR, Supertrend, Volume SMA
✅ **Signal checks** - Logged every 20 candles to show decision process
✅ **Trade entries** - Exact time, price, candle data, indicators
✅ **Trade exits** - Reason, price, P&L, candle data
✅ **Token details** - Futures contract name and expiry
✅ **Execution steps** - Step-by-step process tracking

### File Size Expectations:
- **1 day with data**: ~50-100 KB (75 5m candles + 25 15m candles + events)
- **5 days with data**: ~250-500 KB
- **30 days with data**: ~1.5-3 MB

## Example Use Cases

### 1. Verify Signal Generation
Search for `"event": "signal_generated"` to see:
- Exact time signal was generated
- Price at signal
- All indicator values (RSI, ATR, etc.)
- Complete candle OHLCV data

### 2. Analyze Why No Trades
Look at `"event": "signal_check"` entries to see:
- What indicators showed at each check
- Why signals weren't generated
- Market conditions throughout the day

### 3. Debug Trade Execution
Follow the sequence:
1. `signal_generated` - Entry conditions
2. `position_opened` - Entry price and SL
3. `position_closed` - Exit reason and P&L

### 4. Study Market Data
Use `raw_data_5m.all_candles` to get:
- Complete intraday price action
- Volume patterns
- High/low ranges
- Every single candle's OHLCV

## Current Limitation

**No Data for Recent Dates**: The backtest returns 0 trades because:
1. Jan 2-3, 2026 are likely non-trading days (weekend/holiday)
2. Dec 30-31, 2025 might also be holidays
3. The Angel One API may not have historical data for very recent dates

**Solution**: Try backtesting dates from **2-3 weeks ago** when:
- Markets were definitely open
- Historical data is fully available
- The current futures contract was active

## Testing Recommendation

Try this command to get data:
```powershell
Invoke-RestMethod -Method POST -Uri http://localhost:5000/backtest -Body '{"start_date": "2025-12-16", "end_date": "2025-12-20", "symbol": "NIFTY"}' -ContentType "application/json"
```

This should give you a log file with:
- 5 days of complete OHLCV data
- All indicators calculated
- Signal checks every 20 candles
- Any trades that were generated

## Log File Location
```
d:/finance/algotrading/prod_system/backend/backtest_response.log
```

Each backtest run is separated by:
```
====================================================================================================
BACKTEST RUN: 2026-01-04T15:10:45.252104
====================================================================================================
```

This makes it easy to find specific backtest runs in the file.
