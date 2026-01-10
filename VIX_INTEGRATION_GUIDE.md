# INDIA VIX INTEGRATION - IMPLEMENTATION GUIDE
**Date**: 2026-01-10  
**Feature**: Volatility-Based Risk Management

---

## 📊 INDIA VIX - WHAT & WHY

### **What is India VIX?**
- **Full Name**: India Volatility Index
- **Symbol**: `INDIA VIX`
- **Angel One Token**: `26017` (NSE CM)
- **Description**: Market's expectation of 30-day forward volatility
- **Range**: Typically 10-40 (can spike to 80+ during crashes)

### **Why Use VIX?**
```
VIX = "Fear Gauge" of Indian Markets

✅ Benefits:
1. Prevent trading during panic (VIX > 35)
2. Reduce position size during volatility spikes
3. Widen SL/Targets when market is choppy
4. Increase size during calm periods (VIX < 15)
```

---

## 🔧 IMPLEMENTATION METHODS

### **Method 1: WebSocket (Recommended) ✅**

#### **Advantages**:
- ✅ Real-time updates
- ✅ No API rate limits
- ✅ Same infrastructure as price data
- ✅ Zero latency

#### **Setup**:
```python
# In websocket_price_service.py _on_open() method
def _on_open(self, wsapp):
    # ... existing subscriptions ...
    
    # Add India VIX subscription
    india_vix_token = "26017"
    self._subscribe_tokens([india_vix_token], exchange_type=1)  # NSE CM
    logger.info("📊 Subscribed to India VIX")
```

#### **Data Received**:
```json
{
  "token": "26017",
  "last_traded_price": 1545  // Paise → 15.45
}
```

#### **Storage**:
```python
prices["26017"] = {
    "symbol": "INDIA_VIX",
    "price": 15.45,
    "timestamp": "2026-01-10 22:21:00"
}
```

---

### **Method 2: REST API (Fallback)**

#### **Endpoint**: LTP Quote API
```python
import requests

def fetch_vix_via_api(angel_auth):
    inst = angel_auth.get_instance()
    
    response = inst.ltpData(
        exchange="NSE",
        tradingsymbol="INDIA VIX",
        symboltoken="26017"
    )
    
    if response['status']:
        vix_value = response['data']['ltp']
        return vix_value
    return None
```

#### **When to Use**:
- ⚠️ WebSocket disconnected
- ⚠️ VIX data stale (> 5 minutes)
- ⚠️ Initialization before WS connects

---

## 🎯 INTEGRATION LOGIC

### **1. Position Sizing Adjustment**

```python
# In live_engine.py handle_signal_check()

# After calculating base position size:
base_qty = self.risk_manager.calculate_position_size(...)

# Apply VIX multiplier
vix_data = self.vix_service.get_vix()
if vix_data['status'] == 'OK':
    vix_multiplier = self.vix_service.get_position_size_multiplier(vix_data['vix'])
    adjusted_qty = int(base_qty * vix_multiplier)
    
    logger.info(f"📊 VIX Adjustment: {vix_data['vix']:.2f} → Size: {base_qty} → {adjusted_qty} ({vix_multiplier}x)")
else:
    adjusted_qty = base_qty
```

#### **Example Scenarios**:
| VIX | Regime | Base Qty | Multiplier | Final Qty |
|-----|--------|----------|------------|-----------|
| 11 | VERY_LOW | 100 | 1.2x | 120 |
| 18 | LOW | 100 | 1.0x | 100 |
| 25 | ELEVATED | 100 | 0.7x | 70 |
| 38 | HIGH | 100 | 0.5x | 50 |

---

### **2. Trade Permission Filter**

```python
# In live_engine.py handle_signal_check()
# After PCR check, add VIX check:

# === VIX CHECK (Fail-Safe) ===
vix_allowed, vix_reason = self.vix_service.check_trade_permission(vix_threshold=40.0)
if not vix_allowed:
    logger.critical(f"🚫 VIX BLOCK: {vix_reason}")
    send_telegram_message(f"🚫 TRADING HALTED: {vix_reason}")
    return
elif vix_reason != "OK":
    logger.info(f"ℹ️ VIX Check: {vix_reason}")
```

#### **Block Conditions**:
```python
VIX > 40: "🚫 EXTREME VOLATILITY - Trading halted"
VIX unavailable: "✅ Proceed (Fail-safe)"
VIX < 40: "✅ Trading allowed"
```

---

### **3. Dynamic SL/Target Adjustment**

```python
# In live_engine.py after calculating standard SL/Target:

vix_data = self.vix_service.get_vix()
if vix_data['status'] == 'OK':
    adjustments = self.vix_service.get_sl_target_adjustment(vix_data['vix'])
    
    # Apply adjustments
    trade.stop_loss = entry_price * 0.90 * adjustments['sl_multiplier']
    risk = entry_price - trade.stop_loss
    trade.target = entry_price + (2 * risk * adjustments['target_multiplier'])
    
    logger.info(f"📊 VIX SL/Target Adjust: SL {adjustments['sl_multiplier']}x, Target {adjustments['target_multiplier']}x")
```

#### **Example**:
```
Standard Logic (VIX = 18):
- Entry: ₹200
- SL: ₹180 (10%)
- Target: ₹240 (2R)

High VIX Logic (VIX = 35):
- Entry: ₹200
- SL: ₹173 (13% = 10% * 1.3x)
- Target: ₹254 (3R = 2R * 1.5x)

Reason: More room for whipsaws in volatile markets
```

---

## 📈 VIX REGIME CLASSIFICATION

### **Regime Thresholds**:
```python
VIX < 12:   VERY_LOW     🟢 "Complacency - Watch for spike"
VIX 12-20:  LOW          🟢 "Normal conditions"
VIX 20-25:  NORMAL       🟡 "Moderate volatility"
VIX 25-35:  ELEVATED     🟠 "Reduce size"
VIX > 35:   HIGH         🔴 "Extreme - Consider halt"
```

### **Historical Context**:
```
2019-2020: VIX 12-18 (Calm markets)
Mar 2020:  VIX 80+ (COVID crash)
2021-2023: VIX 15-25 (Normal range)
2024:      VIX 18-22 (Elevated but manageable)
```

---

## 🔄 COMPLETE INTEGRATION FLOW

### **Step 1: Add VIX to WebSocket**
```python
# File: backend/websocket_price_service.py
# In _on_open() method, after futures subscription:

# Subscribe to India VIX
try:
    vix_token = "26017"
    self._subscribe_tokens([vix_token], exchange_type=1)
    logger.info("📊 Subscribed to India VIX")
except Exception as e:
    logger.error(f"❌ VIX subscription failed: {e}")
```

### **Step 2: Initialize VIX Service**
```python
# File: backend/app.py

from vix_service import VIXService

# After ws_price_service initialization:
vix_service = VIXService(ws_price_service, angel_auth)
```

### **Step 3: Pass VIX Service to LiveEngine**
```python
# File: backend/app.py

live_engine = LiveTradingEngine(
    app, 
    angel_auth, 
    strategy_engine, 
    execution_manager, 
    data_loader,
    ws_price_service,
    historical_service,
    vix_service  # NEW
)
```

### **Step 4: Update LiveEngine Constructor**
```python
# File: backend/live_engine.py

def __init__(self, ..., vix_service):
    # ... existing init ...
    self.vix_service = vix_service
```

### **Step 5: Integrate in Signal Check**
```python
# File: backend/live_engine.py handle_signal_check()

# After PCR check:

# VIX Check
vix_allowed, vix_msg = self.vix_service.check_trade_permission()
if not vix_allowed:
    logger.critical(f"🚫 VIX BLOCK: {vix_msg}")
    send_telegram_message(f"🚫 VIX BLOCK: {symbol}\n{vix_msg}")
    return

# VIX Position Sizing
vix_data = self.vix_service.get_vix()
if vix_data['status'] == 'OK':
    vix_mult = self.vix_service.get_position_size_multiplier(vix_data['vix'])
    qty = int(qty * vix_mult)
    logger.info(f"📊 VIX Adjusted Qty: {qty} (VIX: {vix_data['vix']:.2f})")
```

---

## 🖥️ FRONTEND INTEGRATION

### **Add VIX Display to Dashboard**

```javascript
// In App.js

const [vixData, setVixData] = useState(null);

useEffect(() => {
    const fetchVIX = async () => {
        try {
            const res = await axios.get(`${API_URL}/health/vix`);
            if (res.data.status === 'OK') {
                setVixData(res.data);
            }
        } catch (e) { /* silent */ }
    };
    fetchVIX();
    const interval = setInterval(fetchVIX, 60000);
    return () => clearInterval(interval);
}, []);

// Display in header:
{vixData && (
    <div className="flex flex-col">
        <span className="text-[10px] text-slate-500 font-bold">INDIA VIX</span>
        <span className={`font-bold ${
            vixData.regime === 'HIGH' ? 'text-red-500' :
            vixData.regime === 'ELEVATED' ? 'text-orange-500' :
            vixData.regime === 'NORMAL' ? 'text-yellow-500' : 'text-green-500'
        }`}>
            {vixData.vix.toFixed(2)} ({vixData.regime})
        </span>
    </div>
)}
```

### **Create VIX Health Endpoint**

```python
# In backend/app.py

@app.route('/health/vix', methods=['GET'])
def vix_health():
    """
    Get India VIX status and recommendations
    """
    try:
        result = vix_service.get_vix_summary()
        return jsonify(result), 200 if result['status'] == 'OK' else 503
    except Exception as e:
        logger.error(f"VIX Health Error: {e}")
        return jsonify({'status': 'ERROR', 'error': str(e)}), 500
```

---

## 🧪 TESTING

### **Test VIX Fetching**:
```python
# test_vix.py
from vix_service import VIXService

vix_service = VIXService(ws_price_service, angel_auth)

# Test 1: Get VIX
vix_data = vix_service.get_vix()
print(f"VIX: {vix_data}")

# Test 2: Get Summary
summary = vix_service.get_vix_summary()
print(f"Summary: {summary}")

# Test 3: Check Permission
allowed, msg = vix_service.check_trade_permission()
print(f"Trade Allowed: {allowed} - {msg}")
```

### **Test API Endpoint**:
```bash
curl "http://localhost:5000/health/vix"
```

**Expected Response**:
```json
{
  "status": "OK",
  "vix": 18.45,
  "regime": "LOW",
  "position_size_multiplier": 1.0,
  "sl_multiplier": 1.0,
  "target_multiplier": 1.0,
  "trade_allowed": true,
  "recommendation": "✅ Normal trading conditions",
  "timestamp": "2026-01-10T22:21:00"
}
```

---

## 📊 EXAMPLE SCENARIOS

### **Scenario 1: Normal VIX (18)**
```
Signal: NIFTY BUY
Base Qty: 100
VIX: 18.45 (LOW)

VIX Multiplier: 1.0x
Final Qty: 100
SL: 10% (standard)
Target: 20% (standard)
Result: ✅ Normal trade
```

### **Scenario 2: Elevated VIX (28)**
```
Signal: BANKNIFTY SELL
Base Qty: 45
VIX: 28.30 (ELEVATED)

VIX Multiplier: 0.7x
Final Qty: 31 (45 * 0.7)
SL: 13% (10% * 1.3x)
Target: 24% (20% * 1.2x)
Result: ✅ Reduced size, wider stops
```

### **Scenario 3: Extreme VIX (42)**
```
Signal: NIFTY BUY
Base Qty: 100
VIX: 42.10 (HIGH)

VIX Check: ❌ BLOCKED (VIX > 40)
Telegram: "🚫 TRADING HALTED: VIX_TOO_HIGH: 42.10 > 40"
Result: ❌ No trade placed
```

---

## ✅ INTEGRATION CHECKLIST

- [ ] Add VIX to WebSocket subscriptions
- [ ] Create `vix_service.py`
- [ ] Initialize VIX service in `app.py`
- [ ] Pass VIX service to `LiveEngine`
- [ ] Add VIX check in `handle_signal_check()`
- [ ] Apply position size multiplier
- [ ] Apply SL/Target adjustments
- [ ] Create `/health/vix` API endpoint
- [ ] Add VIX display to frontend
- [ ] Test VIX fetching
- [ ] Test position sizing
- [ ] Test trade blocking

---

## 🎯 RECOMMENDED SETTINGS

```python
# Conservative (Safe)
VIX_BLOCK_THRESHOLD = 35
VIX_REDUCE_SIZE_ABOVE = 25

# Moderate (Balanced)
VIX_BLOCK_THRESHOLD = 40
VIX_REDUCE_SIZE_ABOVE = 30

# Aggressive (Risky)
VIX_BLOCK_THRESHOLD = 50
VIX_REDUCE_SIZE_ABOVE = 35
```

---

**Implementation Time**: ~2 hours  
**Complexity**: Medium  
**Risk**: Low (Fail-safe design)  
**Benefit**: High (Better risk management)

---

**Status**: ✅ **READY FOR IMPLEMENTATION**
