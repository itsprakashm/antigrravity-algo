# Option Greeks Integration - System Architecture

## Phase 1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                         FRONTEND (React)                            │
│                      (No changes required)                          │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ HTTP/WebSocket
                             │
┌────────────────────────────▼────────────────────────────────────────┐
│                      FLASK BACKEND (app.py)                         │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  EXISTING ENDPOINTS (Unchanged)                            │    │
│  │  • GET  /health                                            │    │
│  │  • POST /login                                             │    │
│  │  • POST /backtest                                          │    │
│  │  • GET  /trades                                            │    │
│  └────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  NEW ENDPOINT (Phase 1)                              ★ NEW │    │
│  │  • GET  /health/option-greeks                              │    │
│  │      ↓ calls                                               │    │
│  │      greeks_service.validate_greeks_health()               │    │
│  └────────────────────────────────────────────────────────────┘    │
└──────────────────────────┬───────────────────────────┬──────────────┘
                           │                           │
                           │                           │
         ┌─────────────────▼──────────┐   ┌────────────▼───────────────┐
         │  EXISTING SERVICES         │   │  NEW SERVICE (Phase 1)     │
         │  (100% Unchanged)          │   │  ★ option_greeks_service   │
         │  ┌──────────────────────┐  │   │                            │
         │  │ AngelAuth            │  │   │  Methods:                  │
         │  │ StrategyEngine    ◄──┼──┼───┤  • validate_greeks_health()│
         │  │ ExecutionManager     │  │   │  • select_best_option()    │
         │  │ DataLoader           │  │   │  • get_next_expiry()       │
         │  │ BacktestEngine       │  │   │  • _fetch_option_greeks()  │
         │  │ LiveTradingEngine    │  │   │                            │
         │  └──────────────────────┘  │   │  Cache: {(UL, EXP): data}  │
         └────────────────────────────┘   │  TTL: 60 seconds           │
                                          └────────┬───────────────────┘
                                                   │
                                                   │ HTTP POST
                                                   │
                              ┌────────────────────▼────────────────────┐
                              │      Angel One API (External)           │
                              │  POST /optionGreek                      │
                              │  {                                      │
                              │    "name": "NIFTY",                     │
                              │    "expirydate": "09JAN2026"            │
                              │  }                                      │
                              └─────────────────────────────────────────┘
```

## Data Flow: Health Check Request

```
User/Client
    │
    │ GET /health/option-greeks?underlying=NIFTY&expiry=09JAN2026
    │
    ▼
Flask Endpoint
    │
    │ 1. Parse params (underlying, expiry)
    │ 2. Validate inputs
    │ 3. Auto-detect expiry if missing
    │
    ▼
greeks_service.validate_greeks_health(underlying, expiry)
    │
    │ 4. Check cache [(NIFTY, 09JAN2026)]
    │    Cache Hit? → Return cached data
    │    Cache Miss? → Continue below
    │
    ▼
_fetch_option_greeks(underlying, expiry)
    │
    │ 5. Get Angel One access token
    │ 6. Prepare HTTP request
    │ 7. POST to Angel One /optionGreek API
    │
    ▼
Angel One API
    │
    │ 8. Process request
    │ 9. Return option chain with Greeks
    │
    ▼
_fetch_option_greeks() [Response Handler]
    │
    │ 10. Validate response structure
    │ 11. Cache response (60s TTL)
    │ 12. Return to caller
    │
    ▼
validate_greeks_health() [Validation Logic]
    │
    │ 13. Check data array exists
    │ 14. Verify CE/PE count > 0
    │ 15. Validate required fields present
    │ 16. Check numeric validity
    │ 17. Compute statistical summary
    │     - Delta range
    │     - IV range
    │     - Strike counts
    │
    ▼
Flask Endpoint [Response Builder]
    │
    │ 18. Format JSON response
    │ 19. Set appropriate HTTP status
    │     - 200 OK (validation passed)
    │     - 503 Service Unavailable (failed)
    │
    ▼
Client
    │
    └── Receives structured health report
```

## Phase 2 Integration Points (Planned)

```
┌──────────────────────────────────────────────────────────────┐
│                    Live Trading Flow                         │
└──────────────────────────────────────────────────────────────┘

Current (Phase 1):
-----------------
Market Data
    ↓
Strategy Engine (check_entry_signal)
    ↓
Entry Signal: BUY/SELL
    ↓
[Live Engine]
    ↓
Get ATM Strike (simple rounding)
    ↓
Execution Manager (place_order)
    ↓
Trade Placed


Phase 2 (Planned):
------------------
Market Data
    ↓
Strategy Engine (check_entry_signal) ← NO CHANGE
    ↓
Entry Signal: BUY/SELL ← NO CHANGE
    ↓
[Live Engine] ← MODIFICATION HERE
    ↓
    ├─→ Health Check (greeks_service)
    │       ↓ FAIL → Skip Trade + Log
    │       ↓ PASS → Continue
    │
    ├─→ Select Strike (greeks_service)
    │       ↓ No Match → Skip Trade + Log
    │       ↓ Match → Continue with selected strike
    │
    ↓
Execution Manager (place_order) + Greek Metadata ← MODIFICATION
    ↓
Trade Placed (with Greeks logged)
```

## Component Isolation

```
┌─────────────────────────────────────────────────────────┐
│         PROTECTED ZONE (Zero Changes)                   │
│  ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓  │
│  ┃  • Entry Signal Logic (Supertrend + RSI + Vol)  ┃  │
│  ┃  • Exit Logic (SL, TSL, Target, Time)           ┃  │
│  ┃  • Indicator Calculations                       ┃  │
│  ┃  • Risk Management Rules                        ┃  │
│  ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛  │
└─────────────────────────────────────────────────────────┘
                          │
                          │ Signal Output Only
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│         NEW LAYER (Phase 1 & 2)                         │
│  ┌───────────────────────────────────────────────────┐  │
│  │  Option Greeks Service                            │  │
│  │  • Consumes Signals (BUY/SELL)                    │  │
│  │  • Validates Greek Data                           │  │
│  │  • Selects Strike (Phase 2)                       │  │
│  │  • NEVER generates signals                        │  │
│  │  • NEVER modifies entry/exit logic                │  │
│  └───────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

## Cache Architecture

```
greeks_cache = {
    ('NIFTY', '09JAN2026'): {
        'data': [...option chain...],
        'timestamp': datetime(2026, 1, 4, 14, 30, 0)
    },
    ('BANKNIFTY', '09JAN2026'): {
        'data': [...option chain...],
        'timestamp': datetime(2026, 1, 4, 14, 30, 15)
    }
}

Cache Eviction:
- Time-based: 60 seconds since fetch
- Key-based: Per (underlying, expiry) pair
- No memory limit (max ~10 active expiries typical)
```

## Error Propagation

```
Angel One API Error
    ↓
_fetch_option_greeks() logs + returns None
    ↓
validate_greeks_health() returns {"status": "ERROR", "error": "..."}
    ↓
Flask endpoint returns HTTP 503
    ↓
Client receives structured error
    ↓
[Phase 2] Live Engine skips trade OR falls back to ATM
```

## Configuration Toggles (Phase 2)

```python
# config.py

class ProductionConfig:
    # Existing config
    INSTRUMENTS = {...}
    ANGEL_API_KEY = ...
    
    # Phase 2 Config
    USE_OPTION_GREEKS = True  # Master toggle
    GREEKS_HEALTH_CHECK_REQUIRED = True  # Strict or fallback mode
    
    # Greek Filter Overrides (advanced users only)
    # GREEK_DELTA_MIN_CE = 0.45
    # GREEK_DELTA_MAX_CE = 0.60
    # ...
```

## Deployment Strategy

```
Phase 1: Health Check Only
    ↓ (1 week validation)
    Analyze Greek data quality
    Confirm API reliability
    ↓
Phase 2: Paper Trading Integration
    ↓ (1 week testing)
    Monitor strike selection quality
    Compare with/without Greeks
    ↓
Phase 2.1: Live Trading (Small Position)
    ↓ (1 week monitoring)
    Full production rollout
    ↓
Phase 3: Backtest Integration
    (Historical data sourcing TBD)
```

## Monitoring Hooks

```
Logs (Phase 1):
[INFO] Greeks Health Check requested
[INFO] Using cached Greeks
[INFO] Successfully fetched X option greeks
[INFO] Greeks Health Check PASSED

Logs (Phase 2 Preview):
[INFO] Greek-selected strike: NIFTY21000CE | Delta: 0.55
[WARNING] No strike matched filters - TRADE SKIPPED
[ERROR] Greeks health check failed - USING ATM FALLBACK

Metrics (Future):
- Greek filter success rate
- Cache hit rate
- API latency
- Skip rate by underlying
```

## Summary

**Architecture Principles:**
1. ✅ **Separation of Concerns** - Greeks in dedicated service
2. ✅ **Defensive Design** - Failures → trade skips, not crashes
3. ✅ **Minimal Impact** - Existing logic completely untouched
4. ✅ **Testability** - Standalone health endpoint
5. ✅ **Configurability** - Toggle-based enable/disable
6. ✅ **Performance** - Caching reduces API load
7. ✅ **Extensibility** - Ready for Phase 2 integration

**Deployment Safety:**
- No breaking changes
- Backward compatible
- Rollback via config toggle
- Progressive rollout strategy
