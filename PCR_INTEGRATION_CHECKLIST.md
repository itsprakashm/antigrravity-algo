# PCR Integration Checklist (Phase 2 & 4)

## ✅ Implementation Status

- [x] **PCR Service Module** (`backend/pcr_service.py`) created.
  - [x] Implemented `get_pcr(symbol)` logic.
  - [x] Implemented `check_trade_permission(symbol, side)` logic (Phase 4).
  - [x] Caching implemented (60s).
  - [x] Bias determination logic added.

- [x] **API Endpoint** (`backend/app.py`) updated.
  - [x] Added `GET /health/pcr`.
  - [x] Parameter validation (NIFTY/BANKNIFTY).
  - [x] Error handling (returns 503 on data failure).

- [x] **Architecture**
  - [x] Separation of concerns: `PCRService` is distinct from `OptionGreeksService`.
  - [x] Dependency: `PCRService` uses `OptionGreeksService` to fetch raw data (Efficient reuse).

## 🧪 Testing

- [x] **Unit Testing**: `backend/test_pcr_phase2.py` created and passed (handled market closed gracefully).
- [ ] **Live Market Testing**:
  - [ ] Validate `/health/pcr` returns valid numeric PCR (e.g., 0.8, 1.2).
  - [ ] Verify Bias label matches PCR value.
  - [ ] Verify `check_trade_permission` logic (unit test or manual verify).

## 🚀 Next Steps (Integration)

1. **Wait for Market Open**: Test `/health/pcr` on Monday morning.
2. **Review Trade Logs**: Ensure checking PCR doesn't slow down the system (it's cached, so should be fast).
3. **Phase 4 Activation** (Future):
   - Hook `pcr_service.check_trade_permission` into `live_engine.py`.
   - Ensure it respects the "Fail-safe" rule (Trade ALLOWED if PCR data missing).

## Quick Test Command
```bash
curl "http://localhost:5000/health/pcr?underlying=NIFTY"
```

## Expected Response (Success)
```json
{
  "status": "OK",
  "pcr": 0.95,
  "bias": "NEUTRAL",
  "summary": { ... }
}
```
