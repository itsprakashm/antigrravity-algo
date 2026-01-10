# ANGEL ONE WEBSOCKET - DATA FETCHING SUMMARY
**System**: Production Algo Trading System  
**Date**: 2026-01-10

---

## 📡 WHAT WE'RE FETCHING FROM ANGEL ONE WEBSOCKET

### **Subscription Mode**: `MODE 1 = LTP (Last Traded Price)`

**Current Configuration**: We are subscribing to **LTP ONLY** (not full market depth)

---

## 🎯 SUBSCRIBED INSTRUMENTS

### **1. SPOT INDICES** (Exchange Type: NSE CM = 1)
```python
Instruments:
├── NIFTY SPOT (Token: 99926000)
└── BANKNIFTY SPOT (Token: 99926009)

Data Received:
- Last Traded Price (LTP) in paise
- Converted to Rupees: ltp = ltp_paise / 100.0
- Update Frequency: Real-time (as trades happen)
```

**Usage**:
- Dashboard header display
- Market sentiment reference
- Not used for trading signals (futures used instead)

---

### **2. FUTURES** (Exchange Type: NSE FO = 2)
```python
Instruments:
├── NIFTY Current Month Futures
│   └── Example: "NIFTY25JAN24FUT"
└── BANKNIFTY Current Month Futures
    └── Example: "BANKNIFTY25JAN24FUT"

Data Received:
- Last Traded Price (LTP)
- Update Frequency: Real-time
```

**Usage**: **CRITICAL - Core Strategy**
- ✅ Signal generation (Supertrend, RSI, Volume)
- ✅ ATM strike calculation
- ✅ Entry price reference
- ✅ Trend analysis

---

### **3. ATM OPTIONS** (Exchange Type: NSE FO = 2)
#### **Auto-Subscribed Based on Futures Price**

```python
For Each Index (NIFTY/BANKNIFTY):
├── ATM Call (CE)
│   └── Example: "NIFTY25JAN23500CE"
└── ATM Put (PE)
    └── Example: "NIFTY25JAN23500PE"

Data Received:
- Last Traded Price (Option Premium)
- Update Frequency: Real-time

Dynamic Update Logic:
- If NIFTY Futures = 23,450 → ATM = 23,450 (nearest 50)
- If NIFTY Futures = 23,476 → ATM = 23,500 (nearest 50)
- When ATM changes, old strikes unsubscribed, new strikes subscribed
```

**Usage**:
- ✅ Dashboard "ATM Live Monitor" display
- ✅ Entry price for trade execution
- ⚠️ Not used for exit (active trade subscriptions handle that)

---

### **4. ACTIVE TRADE OPTIONS** (Exchange Type: NSE FO = 2)
```python
When Trade is Placed:
├── Specific Strike Option (CE or PE)
│   └── Example: "BANKNIFTY25JAN51200PE"
└── Subscribed until trade exits

Data Received:
- Last Traded Price (Current Premium)
- Update Frequency: Real-time

Subscription Lifecycle:
1. Trade Placed → Subscribe to option token
2. Monitor LTP for SL/Target checks
3. Trade Exited → Unsubscribe (if not ATM)
```

**Usage**: **CRITICAL - Exit Management**
- ✅ Trailing Stop Loss updates
- ✅ Hard Stop Loss monitoring
- ✅ Target achievement detection
- ✅ Real-time P&L calculation

---

## 📊 DATA STRUCTURE RECEIVED

### **WebSocket Message Format**:
```json
{
  "token": "99926000",              // or "tk"
  "last_traded_price": 2345025,     // Paise (÷100 = ₹23,450.25)
  // OR
  "ltp": 2345025,
  // OR  
  "lastTradePrice": 2345025,
  // OR
  "lp": 2345025
}
```

### **What We Extract**:
```python
# From Message
token = message.get('token') or message.get('tk')
ltp_paise = (
    message.get('last_traded_price') or 
    message.get('ltp') or 
    message.get('lastTradePrice') or 
    message.get('lp')
)

# Conversion
ltp_rupees = float(ltp_paise) / 100.0

# Storage
prices[token] = {
    'symbol': 'NIFTY_FUT',      // Human-readable
    'price': 23450.25,          // In Rupees
    'timestamp': datetime.now()
}
```

---

## 🚫 WHAT WE'RE **NOT** FETCHING

### **Not Subscribed** (Available but unused):

| Data Type | Mode | Reason Not Used |
|-----------|------|-----------------|
| **Market Depth** | MODE 2 | Don't need order book |
| **Full 20-Depth** | MODE 3 | Overkill for our strategy |
| **Volume** | Available | Using historical for analysis |
| **Open Interest** | Available | Not implemented yet |
| **Bid/Ask Spread** | Available | Using LTP only |
| **VWAP** | Not available | Calculate separately |
| **Greeks (Delta/Gamma)** | Not via WS | Using REST API instead |

---

## 🔄 DYNAMIC SUBSCRIPTION LOGIC

### **ATM Auto-Update Flow**:
```python
1. NIFTY Futures LTP received: 23,476
2. Calculate ATM Strike: round(23476/50)*50 = 23,500
3. Check if ATM changed: 23,500 != 23,450 (previous)
4. Unsubscribe: NIFTY25JAN23450CE, NIFTY25JAN23450PE
5. Subscribe: NIFTY25JAN23500CE, NIFTY25JAN23500PE
6. Update Dashboard to show new ATM strikes
```

**Smart Throttling**:
- Only updates if ATM strike actually changes
- Prevents redundant subscriptions

---

## 📈 TOTAL SUBSCRIPTIONS (Typical)

### **At Market Start** (No Active Trades):
```
┌─────────────────────────┬────────┐
│ Instrument Type         │ Count  │
├─────────────────────────┼────────┤
│ SPOT Indices            │ 2      │
│ Futures                 │ 2      │
│ ATM Options             │ 4      │
├─────────────────────────┼────────┤
│ TOTAL                   │ 8      │
└─────────────────────────┴────────┘
```

### **During Active Trading** (2 Open Positions):
```
┌─────────────────────────┬────────┐
│ Instrument Type         │ Count  │
├─────────────────────────┼────────┤
│ SPOT Indices            │ 2      │
│ Futures                 │ 2      │
│ ATM Options             │ 4      │
│ Active Trades           │ 2      │
├─────────────────────────┼────────┤
│ TOTAL                   │ 10     │
└─────────────────────────┴────────┘
```

**Note**: If an active trade is at ATM, it's counted once (not double-subscribed)

---

## ⚡ PERFORMANCE & RATE LIMITS

### **WebSocket Specs**:
```yaml
Connection Type: Persistent WebSocket
Protocol: wss://
Update Frequency: Real-time (push-based)
Latency: < 100ms (typical)
Reconnect: Automatic (5s delay)
```

### **Angel One Limits**:
```
✅ WebSocket Subscriptions: Unlimited per connection
✅ No rate limit on WebSocket data
❌ Rate Limit: REST API only (3 req/sec)
```

**Why WebSocket is Superior**:
- ✅ Real-time push updates (no polling)
- ✅ Lower latency
- ✅ No API rate limit concerns
- ✅ Single connection for all instruments

---

## 🔍 DATA QUALITY CHECKS

### **Implemented Safeguards**:

1. **Freshness Check** (10s max age):
```python
age = (datetime.now() - data['timestamp']).total_seconds()
if age > 10:
    return None  # Reject stale data
```

2. **Price Validation**:
```python
if ltp is None or ltp <= 0:
    return None  # Reject invalid prices
```

3. **Token Mapping**:
```python
# Verify token exists before using price
if token not in subscribed_tokens:
    logger.warning("Received data for unsubscribed token")
```

---

## 🎯 USE CASES BY DATA TYPE

### **1. SPOT (NIFTY/BANKNIFTY)**
- ✅ Frontend header display
- ✅ Market overview
- ❌ Not used for trading decisions

### **2. FUTURES**
- ✅ **Signal generation** (Supertrend, RSI)
- ✅ **ATM strike calculation**
- ✅ **Entry timing**
- ✅ **Market trend analysis**

### **3. ATM OPTIONS**
- ✅ **Dashboard monitoring**
- ✅ **Entry price lookup**
- ⚠️ Quick reference (not for active trades)

### **4. ACTIVE TRADE OPTIONS**
- ✅ **SL/Target monitoring**
- ✅ **Trailing SL updates**
- ✅ **Exit triggers**
- ✅ **Real-time P&L**

---

## 🚀 POTENTIAL ENHANCEMENTS

### **What We Could Add** (Not Currently Implemented):

1. **Open Interest (OI)**:
   - Requires MODE 2 subscription
   - Useful for support/resistance

2. **Volume**:
   - Available in MODE 2
   - Currently using historical API

3. **Bid/Ask Spread**:
   - Available in MODE 2
   - Useful for slippage estimation

4. **Tick Count**:
   - Available
   - Can estimate volume spike

---

## 📝 CONFIGURATION

### **Current Settings** (`websocket_price_service.py`):
```python
# Subscription Mode
MODE = 1  # LTP Only

# Exchange Types
NSE_CM = 1    # Spot Indices
NSE_FO = 2    # Futures & Options

# Cache TTL
PRICE_MAX_AGE = 10  # seconds

# Reconnect Delay
RECONNECT_DELAY = 5  # seconds
```

---

## ✅ SUMMARY

**What We Fetch**:
- ✅ **LTP (Last Traded Price)** for ALL subscribed instruments
- ✅ **Real-time push updates** (no polling)
- ✅ **8-10 instruments** simultaneously

**What We DON'T Fetch**:
- ❌ Market Depth
- ❌ Order Book (20-level)
- ❌ Greeks (using REST API instead)
- ❌ Open Interest (could add)

**Data Quality**: Validated, timestamped, and cached with freshness checks

**Strategy**: **LTP-only mode is perfect** for our ATM options + Supertrend strategy

---

**Status**: ✅ **OPTIMIZED FOR PRODUCTION**

The current WebSocket configuration is lean, efficient, and provides all the necessary data for NIFTY/BANKNIFTY F&O trading without unnecessary overhead.
