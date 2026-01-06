# Angel One API Rate Limit Compliance

## Rate Limits (from Screenshot)

### Critical Endpoints Used in Production:

1. **getCandleData** (Historical/Live Candles)
   - 3 req/sec
   - 180 req/min  
   - 5000 req/hour
   - **Current Usage**: Every signal check (60 sec interval) + market indicators
   - **Risk**: Medium (we're calling every 60s for 2 symbols = ~120 calls/hour)

2. **getLtpData** (Last Traded Price)
   - 10 req/sec
   - 500 req/min
   - 5000 req/hour
   - **Current Usage**: Option LTP for entry/exit
   - **Risk**: LOW (used only on trades, not continuous)

3. **optionGreek** (Delta/Greeks)
   - 1 req/sec
   - NA req/min
   - NA req/hour
   - **Current Usage**: On signal generation for delta scoring
   - **Risk**: HIGH if called frequently

4. **placeOrder/modifyOrder**
   - 9 req/sec
   - 500 req/min
   - 1000 req/hour
   - **Current Usage**: Trade execution
   - **Risk**: LOW (max 10 trades/day typical)

5. **getProfile**
   - 3 req/sec
   - 1000 req/hour
   - **Current Usage**: On login/dashboard load
   - **Risk**: LOW (called once per session)

## Current Architecture - Optimized Design

### ✅ WebSocket for Real-Time Prices
We're already using **SmartWebSocketV2** for NIFTY/BANKNIFTY prices:
- **Zero API calls** for live price monitoring
- Updates every tick (~300ms during market hours)
- **Rate Limit Impact**: NONE

### ✅ Periodic Signal Checks (60-second interval)
```python
# live_engine.py - handle_signal_check()
if not last_check or (now - last_check).total_seconds() >= 60:
    # Calls getCandleData for 5m and 15m data
```
**Rate Limit Math**:
- 2 instruments × 1 call/60s = 2 calls/min = 120 calls/hour
- **Usage**: 120/5000 = 2.4% of hourly limit ✅ SAFE

### ✅ Market Indicator Updates (60-second interval, same cycle)
**Rate Limit Math**:
- Already fetches data in same call as signal check
- **No additional API usage**

### ⚠️ Risk Area: Option Greeks (Delta Scoring)
Currently called:
1. On every signal when `signal` is valid  
2. In snapshot generation for UI

**Fix Applied** (from previous work):
```python
# Only fetch Delta from API if there is a valid Signal
if signal:
    d_val = self.get_option_delta(symbol, expiry, strike, opt_type)
else:
    delta = 0.5  # Default visualization
```

**Rate Limit Impact**:
- Max 2 instruments × occasional signals = ~10-20 calls/day
- **Usage**: 20/∞ = negligible ✅ SAFE

### ✅ Exit Monitoring (1-second loop)
Uses **WebSocket prices** for options (if subscribed) or **cached LTP**:
```python
opt_ltp = self.get_ltp(token, symbol)  # getLtpData API
```
**Current Issue**: Calls API every 1s for open positions!

**URGENT FIX NEEDED** ⬇️

---

## 🚨 CRITICAL FIX: Exit Monitoring Rate Limit Violation

### Problem:
```python
# handle_open_trade() runs every 1 second
current_opt_price = self.get_ltp(opt_token, trade.trading_symbol)  
```

If 1 open position exists:
- 1 call/sec = 60 calls/min = 3600 calls/hour
- **EXCEEDS**: 500/min and 5000/hour limits! ❌

### Solution: Implement LTP Caching

```python
class LiveTradingEngine:
    def __init__(self, ...):
        self.ltp_cache = {}  # {token: {'price': float, 'timestamp': datetime}}
        self.ltp_cache_ttl = 2  # seconds (allows 0.5 req/sec per token)
```

---

## Optimization Checklist

### ✅ Already Optimized:
- [x] WebSocket for NIFTY/BANKNIFTY (no API calls)
- [x] 60-second signal check interval
- [x] Delta fetch only on valid signals
- [x] Shared data fetching (getCandleData used for both signal + indicators)

### 🔧 Needs Immediate Fix:
- [ ] **LTP Caching for Exit Monitoring** (see implementation below)
- [ ] **Option Greeks caching** (1-minute TTL)
- [ ] **Add rate limit counters/monitoring**

---

## Recommended Implementation

### 1. LTP Cache with TTL
```python
def get_ltp(self, token, symbol, exchange='NFO', cache_ttl=2):
    """
    Get LTP with intelligent caching.
    
    Args:
        cache_ttl: Time-to-live in seconds (default 2s = max 0.5 req/sec)
    """
    now = datetime.now()
    cache_key = f"{exchange}:{token}"
    
    # Check cache
    if cache_key in self.ltp_cache:
        cached = self.ltp_cache[cache_key]
        age = (now - cached['timestamp']).total_seconds()
        if age < cache_ttl:
            logger.debug(f"LTP Cache Hit: {symbol} = {cached['price']} (age: {age:.1f}s)")
            return cached['price']
    
    # Cache miss - fetch from API
    try:
        res = self.auth.get_instance().ltpData(exchange, symbol, token)
        if res and 'data' in res:
            price = res['data']['ltp']
            self.ltp_cache[cache_key] = {
                'price': price,
                'timestamp': now
            }
            logger.debug(f"LTP API Call: {symbol} = {price}")
            return price
    except Exception as e:
        logger.error(f"Error fetching LTP for {symbol} ({token}): {e}")
    
    return 0.0
```

**New Rate Limit**:
- With 2s TTL: 1 position = 0.5 calls/sec = 30 calls/min = 1800 calls/hour
- **Usage**: 1800/5000 = 36% ✅ SAFE
- For 2 positions: 3600/5000 = 72% ✅ ACCEPTABLE

### 2. Option Greeks Cache
```python
def __init__(self):
    self.greeks_cache = {}  # {f"{symbol}:{expiry}": {'data': list, 'timestamp': datetime}}
    
def get_option_delta(self, symbol, expiry_date, target_strike=None, option_type=None):
    cache_key = f"{symbol}:{expiry_date}"
    now = datetime.now()
    
    # Check cache (60s TTL for Greeks - they don't change rapidly)
    if cache_key in self.greeks_cache:
        cached = self.greeks_cache[cache_key]
        age = (now - cached['timestamp']).total_seconds()
        if age < 60:
            greeks_list = cached['data']
            # ... rest of logic using cached data
    
    # Cache miss - fetch from API
    # ... (only called max once per minute per expiry)
```

**New Rate Limit**:
- Max 2 instruments × 1 call/60s = 2 calls/min = 120 calls/hour
- **Usage**: 120/∞ negligible ✅ SAFE

---

## Rate Limit Monitoring Dashboard

### Add Counters
```python
class RateLimitMonitor:
    def __init__(self):
        self.counters = {
            'getCandleData': {'sec': 0, 'min': 0, 'hour': 0},
            'getLtpData': {'sec': 0, 'min': 0, 'hour': 0},
            'optionGreek': {'sec': 0, 'min': 0, 'hour': 0},
        }
        self.reset_timers()
    
    def increment(self, api_name):
        self.counters[api_name]['sec'] += 1
        self.counters[api_name]['min'] += 1
        self.counters[api_name]['hour'] += 1
    
    def check_limit(self, api_name):
        # Return True if we're approaching limit (80% threshold)
        limits = {
            'getCandleData': {'sec': 3, 'min': 180, 'hour': 5000},
            'getLtpData': {'sec': 10, 'min': 500, 'hour': 5000},
            'optionGreek': {'sec': 1},
        }
        # ... implementation
```

---

## Production Deployment Priority

1. **CRITICAL** (Deploy Today): LTP Caching for exit monitoring
2. **HIGH** (Deploy This Week): Greeks caching  
3. **MEDIUM**: Rate limit monitoring
4. **LOW**: Advanced WebSocket for option prices (future enhancement)

---

**Status**: Draft implementation below ⬇️
