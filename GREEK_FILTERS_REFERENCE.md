# Option Greek Filters - Quick Reference

## Strike Selection Criteria (STRICT - DO NOT MODIFY)

### Signal → Option Type Mapping

| Entry Signal | Option Type | Rationale |
|--------------|-------------|-----------|
| BUY (Bullish) | CE (Call) | Profit from price increase |
| SELL (Bearish) | PE (Put) | Profit from price decrease |

---

## Greek Filter Thresholds

### Delta (Primary Filter)

**Call Options (CE):**
- Minimum: `0.45`
- Maximum: `0.60`
- Target: `0.55` (closest preferred)

**Put Options (PE):**
- Minimum: `-0.60`
- Maximum: `-0.45`
- Target: `-0.55` (closest preferred)

**Rationale:** ATM/Near-ATM strikes with balanced risk-reward

---

### Gamma (Sensitivity Filter)

- Minimum: `0.0015`
- Maximum: No limit

**Rationale:** Ensures sufficient price sensitivity without excessive volatility

---

### Theta (Time Decay Filter)

- Maximum (Absolute): `6`
- Calculation: `abs(theta) <= 6`

**Rationale:** Limits time decay cost to acceptable levels

---

### Implied Volatility (IV)

- Maximum: `30` (percentage)

**Rationale:** Avoids overpriced options during high volatility spikes

---

### Trade Volume (Liquidity Filter)

- Minimum: `10,000` contracts

**Rationale:** Ensures sufficient liquidity for entry/exit without slippage

---

## Selection Algorithm

1. **Filter by Option Type** (CE or PE based on signal)
2. **Apply All Greek Filters** (AND logic - must pass all)
3. **Sort by Delta Closeness** to target (0.55 or -0.55)
4. **Secondary Sort by Volume** (higher is better)
5. **Select Top Strike**

---

## Example Scenarios

### Scenario 1: BUY Signal, NIFTY @ 21,000

**Greek Filter Results:**

| Strike | Type | Delta | Gamma | Theta | IV | Volume | Status |
|--------|------|-------|-------|-------|----|----|--------|
| 21000 | CE | 0.52 | 0.0020 | -4.2 | 18.5 | 50,000 | ✅ PASS |
| 21050 | CE | 0.48 | 0.0018 | -3.8 | 19.2 | 45,000 | ✅ PASS |
| 21100 | CE | 0.42 | 0.0016 | -3.5 | 20.1 | 40,000 | ❌ Delta too low |
| 20950 | CE | 0.58 | 0.0021 | -4.5 | 17.8 | 55,000 | ✅ PASS |

**Selection:**
- Valid strikes: 21000, 21050, 20950
- Delta closest to 0.55: **21000 (0.52)**
- Selected: **NIFTY 21000 CE**

---

### Scenario 2: SELL Signal, BANKNIFTY @ 45,000

**Greek Filter Results:**

| Strike | Type | Delta | Gamma | Theta | IV | Volume | Status |
|--------|------|-------|-------|-------|----|----|--------|
| 45000 | PE | -0.53 | 0.0019 | -5.1 | 22.3 | 60,000 | ✅ PASS |
| 44900 | PE | -0.58 | 0.0022 | -5.8 | 23.5 | 55,000 | ✅ PASS |
| 45100 | PE | -0.48 | 0.0017 | -4.2 | 21.0 | 50,000 | ✅ PASS |
| 45000 | PE | -0.53 | 0.0019 | -7.2 | 22.3 | 60,000 | ❌ Theta too high |

**Selection:**
- Valid strikes: 45000, 44900, 45100
- Delta closest to -0.55: **44900 (-0.58)** but 45000 (-0.53) is closer
- Selected: **BANKNIFTY 45000 PE**

---

### Scenario 3: No Valid Strike (Trade Skipped)

**BUY Signal, NIFTY @ 21,000**

All CE strikes fail filters:
- Delta < 0.45 or Delta > 0.60
- OR Gamma < 0.0015
- OR abs(Theta) > 6
- OR IV > 30
- OR Volume < 10,000

**Action:** Trade SKIPPED  
**Log:** "No strike matched Greek filters - TRADE SKIPPED"

---

## Filter Bypass Conditions

### Hard Failures (Trade MUST be Skipped)

1. **Health Check Fails**
   - Angel One API down
   - No Greek data available
   - Invalid/corrupt data

2. **No Strike Matches Filters**
   - All strikes filtered out
   - No liquidity in acceptable range

### Soft Failures (Fallback to ATM)

**Only if:** `config.GREEKS_HEALTH_CHECK_REQUIRED = False`

3. **Greek Service Timeout**
   - API response > 10 seconds
   - Fallback to simple ATM strike

---

## Monitoring & Logging

### What Gets Logged (Per Trade Attempt)

✅ Entry signal (BUY/SELL)  
✅ Spot price at signal  
✅ Expiry date used  
✅ Health check status  
✅ Total strikes available  
✅ Strikes after filtering  
✅ Selected strike details:
   - Symbol
   - Delta, Gamma, Theta, IV
   - Trade Volume
   - LTP

### What Gets Saved to Database

If trade placed:
- `entry_delta`
- `entry_gamma`
- `entry_theta`
- `entry_iv`
- `entry_volume`

If trade skipped:
- `greek_selection_skipped = True`
- `greek_skip_reason = "Health check failed" | "No valid strikes"`

---

## Performance Expectations

### Strike Selection Success Rate

**Target:** 70-90% of signals should find valid strikes

**If < 70%:** Filters may be too strict (review thresholds)  
**If > 95%:** Filters may be too loose (not adding value)

### Impact on Trade Frequency

**Expected:** 10-30% reduction in total trades  
**Rationale:** Quality over quantity

### Impact on Win Rate

**Target:** Maintain or improve existing win rate  
**Hypothesis:** Better Delta alignment = better entries

---

## Troubleshooting

### Issue: All Trades Being Skipped

**Check:**
1. Is Angel One API accessible?
2. Are you logged in?
3. Is expiry date correct?
4. Health check endpoint returning OK?

**Debug:**
```bash
curl "http://localhost:5000/health/option-greeks?underlying=NIFTY"
```

---

### Issue: Poor Strike Selection

**Check:**
1. Review logged Greek values
2. Compare selected vs available strikes
3. Verify Delta distribution in option chain

**Adjust:** Only if data proves filters are misaligned

---

## Summary

**Greek filtering is DEFENSIVE:**
- Protects against bad strikes
- Ensures liquidity
- Maintains ATM/Near-ATM positioning
- Avoids overpriced options

**NOT offensive:**
- Does not generate signals
- Does not predict direction
- Does not override strategy

**Philosophy:** Better to skip a trade than take a poor-quality strike.
