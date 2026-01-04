# PCR Integration - Phase 2 & 4 Summary

## ✅ Phase 2: PCR Health API

### Overview
A new service `PCRService` has been created to fetch the Put-Call Ratio (PCR) using Angel One's official **PCR API Endpoint**.
A new endpoint `GET /health/pcr` exposes this data for validation.

---

## Service Architecture

**File:** `backend/pcr_service.py`

**Key Responsibilities:**
1. **Fetch PCR Data**: Uses Angel One API `GET /putCallRatio`.
   - Returns a list of all instruments with their PCR.
2. **Map Symbols**:
   - Maps generic `NIFTY` to the specific Futures contract (e.g., `NIFTY29JAN26FUT`).
   - Maps `BANKNIFTY` similarly.
3. **Determine Market Bias**:
   - `BULLISH`: PCR > 1.05
   - `BEARISH`: PCR < 0.95
   - `NEUTRAL`: 0.95 - 1.05
4. **Cache Data**: Caches the *entire* API response for 60 seconds to serve multiple symbol requests efficiently.

---

## API Endpoint: GET /health/pcr

### Purpose
Validate PCR data quality and availability.

### Usage
```bash
curl "http://localhost:5000/health/pcr?underlying=NIFTY"
```

### Response Format
```json
{
  "status": "OK",
  "symbol": "NIFTY",
  "trading_symbol": "NIFTY29JAN26FUT",
  "pcr": 0.85,
  "bias": "BEARISH",
  "timestamp": "2026-01-04T19:30:00"
}
```

---

## ✅ Phase 4: PCR Trade Permission Filter

### Rules Implementation
The service includes a `check_trade_permission(symbol, side)` method.

**Filtering Logic:**
- **BUY Signal**: Blocked if `PCR > 1.3` (Market Overbought/Reversal Risk)
- **SELL Signal**: Blocked if `PCR < 0.7` (Market Oversold/Reversal Risk)
- **Fail-safe**: If PCR data is unavailable, trading acts based on "fail-safe" mode (ALLOW trade).

---

## Next Steps

1. **Test PCR Endpoint**: Verify it returns valid data during market hours.
2. **Integrate into Live Engine**:
   - Call `check_trade_permission()` before `select_best_option()`.

