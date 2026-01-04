# Option Greeks Phase 1 - Quick Start Guide

## 🚀 Getting Started in 5 Minutes

---

## Prerequisites

✅ Backend server installed and working  
✅ Angel One account configured  
✅ System already running for live/backtest trading  

**No new dependencies required!**

---

## Step 1: Start Backend (If Not Running)

```powershell
cd backend
py app.py
```

**Expected Output:**
```
[INFO] Angel One Login Successful
* Running on http://127.0.0.1:5000
```

---

## Step 2: Verify Basic Health

```powershell
curl http://localhost:5000/health
```

**Expected Response:**
```json
{
  "status": "ok",
  "mode": "PAPER"
}
```

✅ If you see this, your backend is ready!

---

## Step 3: Test Option Greeks Health Check

### Test NIFTY (Auto-detect expiry)

```powershell
curl "http://localhost:5000/health/option-greeks?underlying=NIFTY"
```

**Expected Response (Success):**
```json
{
  "status": "OK",
  "underlying": "NIFTY",
  "expiry": "09JAN2026",
  "summary": {
    "total_strikes": 120,
    "ce_count": 60,
    "pe_count": 60,
    "delta_range": [0.05, 0.62],
    "iv_range": [12.1, 29.8],
    "timestamp": "2026-01-04T18:30:00"
  }
}
```

### Test BANKNIFTY (Specific expiry)

```powershell
curl "http://localhost:5000/health/option-greeks?underlying=BANKNIFTY&expiry=08JAN2026"
```

---

## Step 4: Run Automated Tests

```powershell
cd backend
py test_greeks_phase1.py
```

**Expected Output:**
```
🚀🚀🚀🚀🚀🚀🚀🚀🚀🚀🚀🚀🚀🚀🚀
OPTION GREEKS PHASE 1 - TEST SUITE
🚀🚀🚀🚀🚀🚀🚀🚀🚀🚀🚀🚀🚀🚀🚀

TEST 1: Basic Health Check
✅ PASS

TEST 2: Option Greeks Health Check - NIFTY
✅ VALIDATION PASSED!

TEST 3: Option Greeks Health Check - BANKNIFTY
✅ VALIDATION PASSED!

TEST 4: Invalid Underlying
✅ PASS

Test Summary:
basic_health...................... ✅ PASS
greeks_nifty...................... ✅ PASS
greeks_banknifty.................. ✅ PASS
invalid_input..................... ✅ PASS

Total: 4/4 tests passed
🎉 ALL TESTS PASSED! Phase 1 is ready.
```

---

## Step 5: Check Backend Logs

Look for these log messages in your backend console:

```
[INFO] Greeks Health Check requested: NIFTY 09JAN2026
[INFO] Fetching Option Greeks for NIFTY 09JAN2026
[INFO] Successfully fetched 120 option greeks
[INFO] Greeks Health Check PASSED for NIFTY 09JAN2026
```

---

## Troubleshooting

### Problem: "Not logged in" or authentication errors

**Solution:**
```powershell
# Login via API
curl -X POST http://localhost:5000/login
```

OR use your frontend login page.

---

### Problem: "No data returned from Angel One API"

**Possible Causes:**
1. Angel One session expired → Re-login
2. Invalid expiry date → Try different expiry or omit parameter
3. Market closed → Data may be unavailable outside trading hours

**Solution:**
```powershell
# Check user profile
curl http://localhost:5000/user-profile

# Try auto-detect expiry
curl "http://localhost:5000/health/option-greeks?underlying=NIFTY"
```

---

### Problem: "Could not determine next expiry date"

**Solution:** Provide explicit expiry date:
```powershell
curl "http://localhost:5000/health/option-greeks?underlying=NIFTY&expiry=09JAN2026"
```

**Expiry Format:** `DDMMMYYYY` (e.g., `09JAN2026`, `15FEB2026`)

---

### Problem: HTTP 503 "Empty options chain"

**Likely Cause:** Expiry date has passed or is too far in future

**Solution:** Use current week's expiry:
- NIFTY: Thursday
- BANKNIFTY: Wednesday

```powershell
# Let system auto-detect
curl "http://localhost:5000/health/option-greeks?underlying=NIFTY"
```

---

## Understanding the Response

### Success Response Breakdown

```json
{
  "status": "OK",              // ← Validation passed
  "underlying": "NIFTY",       // ← Index tested
  "expiry": "09JAN2026",       // ← Expiry used
  "summary": {
    "total_strikes": 120,      // ← Total option strikes available
    "ce_count": 60,            // ← Call options count
    "pe_count": 60,            // ← Put options count
    "delta_range": [0.05, 0.62], // ← Delta min/max across all strikes
    "iv_range": [12.1, 29.8],    // ← IV% min/max
    "timestamp": "..."         // ← When data was fetched
  }
}
```

**What to Look For:**
- ✅ `status: OK` → Greek data is valid
- ✅ `total_strikes > 100` → Good option chain depth
- ✅ `ce_count == pe_count` → Balanced chain
- ✅ `delta_range` covers 0.45-0.60 → ATM strikes available
- ✅ `iv_range` is reasonable (< 30% typical)

---

### Error Response Breakdown

```json
{
  "status": "ERROR",
  "underlying": "NIFTY",
  "expiry": "09JAN2026",
  "error": "No data returned from Angel One API"
}
```

**Common Errors:**
- `"No data returned from Angel One API"` → API down or auth failed
- `"Empty options chain"` → Invalid expiry date
- `"Missing field 'delta' in option data"` → Data quality issue
- `"Could not determine next expiry date"` → Date calculation failed

---

## What This Means for Your Trading

### Phase 1 (Current):
- ✅ Health check validates Greek data quality
- ✅ No impact on live trading yet
- ✅ Diagnostic tool for Phase 2 preparation

### Phase 2 (Planned):
When Phase 2 is enabled:
- Entry signals still come from Supertrend + RSI + Volume
- Greeks will filter strike selection (Delta 0.45-0.60)
- Trades skipped if no valid strike found

---

## Next Steps

### Daily Monitoring (This Week)

Run health check 2-3 times per day:

```powershell
# Morning (9:30 AM)
curl "http://localhost:5000/health/option-greeks?underlying=NIFTY"

# Midday (1:00 PM)
curl "http://localhost:5000/health/option-greeks?underlying=BANKNIFTY"

# Before close (3:00 PM)
curl "http://localhost:5000/health/option-greeks?underlying=NIFTY"
```

**Goal:** Validate Angel One Greek API is stable and reliable.

---

### What to Log

For each test, record:
- [ ] Timestamp
- [ ] Status (OK/ERROR)
- [ ] Total strikes returned
- [ ] Delta range
- [ ] IV range
- [ ] Any errors

**After 5-7 days**, you'll have confidence that:
1. Greek data is consistently available
2. Data quality is good (no missing fields)
3. API is reliable (no frequent failures)

---

### When You're Ready for Phase 2

Once you're confident in Phase 1:

1. Review `OPTION_GREEKS_PHASE2_PLAN.md`
2. Approve Greek filter thresholds
3. Decide on rollout strategy (paper → live)
4. Give approval to proceed with code integration

---

## Quick Reference Card

### Endpoints
```
GET /health                              # Basic health check
GET /health/option-greeks                # Greek validation (new)
GET /user-profile                        # Angel One profile
POST /login                              # Angel One login
```

### Test Commands
```powershell
# Basic health
curl http://localhost:5000/health

# NIFTY Greeks
curl "http://localhost:5000/health/option-greeks?underlying=NIFTY"

# BANKNIFTY Greeks
curl "http://localhost:5000/health/option-greeks?underlying=BANKNIFTY"

# Full test suite
cd backend
py test_greeks_phase1.py
```

### Documentation Files
```
OPTION_GREEKS_PHASE1.md        # Phase 1 complete guide
OPTION_GREEKS_PHASE2_PLAN.md   # Phase 2 implementation plan
GREEK_FILTERS_REFERENCE.md     # Filter thresholds reference
OPTION_GREEKS_SUMMARY.md       # Executive summary
OPTION_GREEKS_ARCHITECTURE.md  # System architecture
OPTION_GREEKS_CHECKLIST.md     # Delivery checklist
OPTION_GREEKS_QUICKSTART.md    # This guide
```

---

## Summary

**What You Can Do Now:**
1. ✅ Test Greek data availability via API
2. ✅ Validate data quality (numeric, complete, balanced)
3. ✅ Monitor API reliability over time
4. ✅ Prepare for Phase 2 integration

**What's Protected:**
- Your existing trading logic (100% unchanged)
- Entry/exit signals (working as before)
- Backtest/live engines (no modifications)

**What's New:**
- Health check endpoint for Greek validation
- Diagnostic tool for strike quality analysis
- Foundation for Phase 2 Greek filtering

---

**That's it! You're ready to test Phase 1. Happy testing! 🚀**

---

**Need Help?**
- Check backend logs for detailed error messages
- Review `OPTION_GREEKS_SUMMARY.md` for architecture overview
- See `OPTION_GREEKS_CHECKLIST.md` for troubleshooting
