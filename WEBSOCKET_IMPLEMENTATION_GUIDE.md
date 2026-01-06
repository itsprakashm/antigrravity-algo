# PRODUCTION WEBSOCKET IMPLEMENTATION - COMPLETE GUIDE

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    FRONTEND (React)                         │
│  - Dashboard with real-time NIFTY/BANKNIFTY futures prices │
│  - ATM CE/PE prices (live updates)                         │
│  - Active trade monitoring                                  │
└────────────────────┬────────────────────────────────────────┘
                     │ Socket.IO
                     ▼
┌─────────────────────────────────────────────────────────────┐
│                  FLASK BACKEND (app.py)                     │
│  - WebSocket Price Service (SINGLE source of truth)        │
│  - ATM Option Service                                       │
│  - Historical Data Service (REST - candles only)           │
│  - Instrument Master Resolver                              │
└─────────────────────────────────────────────────────────────┘
                     │
         ┌───────────┴───────────┐
         ▼                       ▼
┌──────────────────┐    ┌─────────────────┐
│ Angel WebSocket  │    │  Angel REST API │
│  (Live Prices)   │    │  (History Only) │
│                  │    │                 │
│ - Futures LTP    │    │ - getCandleData │
│ - Options LTP    │    │ - (NO getLtpData)
│ - Real-time ticks│    │                 │
└──────────────────┘    └─────────────────┘
```

---

## Data Flow: Live Prices (WebSocket ONLY)

### 1. Futures Prices (Always Subscribed)

```
Angel WebSocket
    ↓ (Futures tick)
WebSocketPriceService
    ↓ (Store + Calculate ATM)
    ├─> SocketIO Emit (Frontend)
    ├─> ATM Update Check
    └─> Price Callbacks (Live Engine)
```

### 2. ATM Option Prices (Dynamic Subscription)

```
Futures Price Update
    ↓
ATM Strike Calculation (from FUTURES LTP)
    ↓
Strike Changed?
    ├─ NO → Skip
    └─ YES → Update Subscription
              ↓
        Unsubscribe old ATM
        Subscribe new ATM (CE + PE)
              ↓
        WebSocket → New ATM prices → Frontend
```

### 3. Active Trade Prices

```
Trade Entry
    ↓
Subscribe to Option Token
    ↓
WebSocket → Option LTP → Exit Monitoring
    ↓
Trade Exit
    ↓
Unsubscribe (if not ATM)
```

---

## Data Flow: Historical Data (REST API ONLY)

### Signal Generation

```
Every 60 seconds
    ↓
Historical Data Service
    ↓
getCandleData(5m, 15m) - REST API
    ↓
Calculate Indicators
    ↓
Strategy Check
    ↓
Entry Signal?
```

### Backtest

```
User Request
    ↓
Historical Data Service
    ↓
getCandleData(Daily/Hourly) - REST API
    ↓
Backtest Engine
    ↓
Results
```

---

## Service Responsibilities

### WebSocket Price Service (`websocket_price_service.py`)
✅ **SINGLE source of truth for live prices**
- Manages all WebSocket subscriptions
- Stores real-time prices in memory
- Emits to frontend via SocketIO
- Auto-updates ATM subscriptions
- Handles reconnection

❌ **NEVER uses**:
- REST API for prices

### ATM Option Service (`atm_option_service.py`)
✅ **ATM calculation**
- Uses FUTURES LTP (not spot!)
- NIFTY: round(fut / 50) * 50
- BANKNIFTY: round(fut / 100) * 100

❌ **NEVER**:
- Hardcoded strikes

### Historical Data Service (`historical_data_service.py`)
✅ **Historical candles ONLY**
- getCandleData API
- For indicators, backtests

❌ **PROHIBITED**:
- getLtpData
- Any live price fetching

### Instrument Master Resolver (`instrument_master_resolver.py`)
✅ **Token resolution**
- All tokens from InstrumentMaster DB
- Fast caching
- Symbol → Token mapping

❌ **NEVER**:
- Hardcoded tokens

---

## Integration Checklist

### app.py Changes

```python
from websocket_price_service import WebSocketPriceService
from atm_option_service import ATMOptionService
from historical_data_service import HistoricalDataService
from instrument_master_resolver import InstrumentMasterResolver

# Initialize services
instrument_resolver = InstrumentMasterResolver(app)
atm_service = ATMOptionService()
historical_service = HistoricalDataService(angel_auth)

# Initialize WebSocket Price Service (replaces old ticker)
ws_price_service = WebSocketPriceService(
    angel_auth, 
    socketio, 
    app.config,
    instrument_resolver
)

# Start WebSocket in background
def start_websocket():
    # Wait for login
    while not angel_auth.auth_data.get('jwtToken'):
        time.sleep(2)
    ws_price_service.start()

threading.Thread(target=start_websocket, daemon=True).start()
```

### live_engine.py Changes

```python
# OLD (REMOVE THIS)
current_opt_price = self.get_ltp(token, symbol)  # ❌ REST API

# NEW (USE THIS)
current_opt_price = self.ws_price_service.get_price(token)  # ✅ WebSocket
```

### Frontend Changes

Add to Dashboard:

```javascript
// Listen for price updates
socket.on('price_update', (data) => {
    const { symbol, price, type } = data;
    
    if (type === 'FUTURES') {
        setFuturesPrices(prev => ({ ...prev, [symbol]: price }));
    } else if (type === 'ATM_OPTION') {
        setAtmPrices(prev => ({ ...prev, [symbol]: price }));
    }
});

// Display
<div>
    <h3>NIFTY Futures: {futuresPrices.NIFTY_FUT}</h3>
    <div>
        ATM CE: {atmPrices.NIFTY_ATM_CE}
        ATM PE: {atmPrices.NIFTY_ATM_PE}
    </div>
</div>
```

---

## Subscription Management Rules

### Always Subscribed
1. NIFTY Futures
2. BANKNIFTY Futures

### Dynamically Subscribed
1. NIFTY ATM CE  ← Updates when ATM changes
2. NIFTY ATM PE  ← Updates when ATM changes
3. BANKNIFTY ATM CE
4. BANKNIFTY ATM PE

### Trade-Specific Subscriptions
1. Active trade option ← Subscribed on entry
2. Kept until exit
3. Not unsubscribed if it becomes ATM

---

## Error Handling

### WebSocket Disconnect
```python
if not ws_price_service.is_connected():
    # Frontend shows "Disconnected" banner
    # Pause new entries
    # Continue exit checks with last known price (if fresh)
    pass
```

### Token Resolution Failure
```python
token = instrument_resolver.get_option_token(...)
if not token:
    logger.error("Token not found - skip subscription")
    # DO NOT fallback to REST API
```

---

## Testing Checklist

### ✅ Mandatory Validations

- [ ] Dashboard shows NIFTY Futures LTP (real-time)
- [ ] Dashboard shows BANKNIFTY Futures LTP (real-time)
- [ ] Dashboard shows NIFTY ATM CE price
- [ ] Dashboard shows NIFTY ATM PE price
- [ ] Dashboard shows BANKNIFTY ATM CE price
- [ ] Dashboard shows BANKNIFTY ATM PE price
- [ ] ATM updates when futures price crosses strike boundary
- [ ] Active trade price comes from WebSocket (not REST)
- [ ] No getLtpData API calls in logs
- [ ] getCandleData only used for historical data
- [ ] All tokens resolved from InstrumentMaster DB

### ❌ Prohibited (Must Fail Test)

- [ ] calling ws_price_service.get_ltp() ← Doesn't exist!
- [ ] Hardcoded strike prices
- [ ] Hardcoded tokens
- [ ] REST API for live prices
- [ ] ATM calculated from spot price (must be futures)

---

## Deployment Steps

1. **Backup Current Code**
```bash
git commit -m "Backup before WebSocket refactor"
```

2. **Add New Services**
- `websocket_price_service.py` ✅ Created
- `atm_option_service.py` ✅ Created
- `historical_data_service.py` ✅ Created
- `instrument_master_resolver.py` ✅ Created

3. **Update app.py**
- Import new services
- Initialize WebSocket Price Service
- Remove old websocket_ticker usage

4. **Update live_engine.py**
- Inject ws_price_service
- Replace get_ltp() calls with ws_price_service.get_price()
- Subscribe active trades to WebSocket

5. **Update Frontend**
- Add futures price display
- Add ATM prices display
- Handle new price_update event types

6. **Test**
- Run full validation checklist
- Monitor WebSocket logs
- Verify no REST API calls for live prices

---

## Performance Targets

| Metric | Target | 
|--------|--------|
| Price Update Latency | < 500ms |
| ATM Recalculation | Only on strike change |
| WebSocket Reconnect | < 5 seconds |
| Memory Usage | < 100MB for price storage |
| API Rate Limit Usage | < 50% (historical only) |

---

## Monitoring

### Key Logs to Watch

```
✅ Angel One WebSocket Connected
📡 Subscribed to NIFTY & BANKNIFTY Futures
🔄 ATM Strike Changed: NIFTY 23400 → 23450
📡 Subscribed to 2 tokens (options)
📡 Unsubscribed from 2 tokens (old ATM)
✅ Active Trade Subscribed: NIFTY 23450 CE
```

### Error Patterns

```
❌ WebSocket Error: <error>
❌ Failed to resolve [X] tokens
⚠️ Option not found: NIFTY 23450 CE exp=2026-01-09
```

---

## Migration Path (OLD → NEW)

### Phase 1: Setup (Now)
- Add new service files ✅
- Update imports
- Initialize services

### Phase 2: WebSocket Integration
- Replace old ticker with WebSocketPriceService
- Test subscriptions

### Phase 3: Live Engine Update
- Remove get_ltp() REST calls
- Use WebSocket prices

### Phase 4: Frontend Update
- Add dashboard components
- Real-time price display

### Phase 5: Validation & Production
- Full testing
- Deploy

---

**Next Step**: Update app.py to integrate WebSocketPriceService
