# Option Greeks Integration - Phase 2 Implementation Plan

## Overview
Phase 2 integrates Greek-based strike selection into live trading and backtesting.

**CRITICAL CONSTRAINT:** Greeks are ONLY used for strike selection AFTER direction is determined by existing logic.

---

## Current State (Phase 1 Complete)

✅ `OptionGreeksService` class implemented  
✅ `validate_greeks_health()` method working  
✅ `select_best_option()` method implemented (not yet called)  
✅ Health check API endpoint `/health/option-greeks` live  
✅ Caching mechanism in place  
✅ No impact on existing trading logic  

---

## Phase 2 Changes Required

### 1. Modify `live_engine.py` 

**Current Flow:**
```
Entry Signal Generated (BUY/SELL)
    ↓
Select ATM Strike (simple rounding)
    ↓
Place Option Order
```

**New Flow:**
```
Entry Signal Generated (BUY/SELL)  ← NO CHANGE
    ↓
Run Greeks Health Check
    ↓ (if FAIL)
    Skip Trade & Log
    ↓ (if PASS)
Select Strike Using Greeks (Delta 0.45-0.60)
    ↓ (if no match)
    Skip Trade & Log
    ↓ (if match)
Place Option Order with Selected Strike
```

**Code Location:** `backend/live_engine.py`  
**Method to Modify:** `_check_entry_and_place_order()`

**Changes:**
1. Import `greeks_service` from app globals
2. After signal generation, call health check
3. If health OK, call `select_best_option(signal, underlying, expiry, spot)`
4. Use returned strike, symbol, and token for order placement
5. Log selected Greek values (delta, gamma, theta, IV, volume)
6. If no valid strike, skip trade with clear log message

---

### 2. Modify `backtest_engine.py`

**Current Flow:**
```
Load Historical Candles
    ↓
Generate Signals (each 5-min bar)
    ↓
Use ATM Strike
    ↓
Record Trade with Entry/Exit Prices
```

**New Flow:**
```
Load Historical Candles  ← NO CHANGE
    ↓
Generate Signals (each 5-min bar)  ← NO CHANGE
    ↓
Fetch Greeks for Historical Date (!!!)
    ↓ (if unavailable)
    Skip Trade for that day
    ↓ (if available)
Select Strike Using Greeks
    ↓
Record Trade with Greek Metadata
```

**CRITICAL BACKTEST REQUIREMENT:**

Greeks MUST be fetched for the **historical date** being backtested.

**Problem:**  
Angel One Option Greek API may not provide historical Greek data.

**Solutions:**
1. **Option A (Ideal):** Angel One supports historical Greeks via date parameter
2. **Option B (Fallback):** Use Black-Scholes to estimate Greeks from historical option prices
3. **Option C (Conservative):** Skip backtesting with Greeks; only use in live trading

**Recommended Approach:** Option C initially, then explore Option A/B.

**Phase 2 Initial Scope:** Live Trading Only.  
**Phase 2.1 Extended Scope:** Backtest integration after live validation.

---

### 3. Add Greek Metadata to TradeInfo Model

**Current Model:** `backend/models.py`

```python
class TradeInfo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(20))
    trading_symbol = db.Column(db.String(50))
    side = db.Column(db.String(10))
    entry_price = db.Column(db.Float)
    exit_price = db.Column(db.Float)
    # ... existing fields
```

**Add Greek Fields:**
```python
# Greek Metadata (Phase 2)
entry_delta = db.Column(db.Float, nullable=True)
entry_gamma = db.Column(db.Float, nullable=True)
entry_theta = db.Column(db.Float, nullable=True)
entry_iv = db.Column(db.Float, nullable=True)
entry_volume = db.Column(db.Integer, nullable=True)
greek_selection_skipped = db.Column(db.Boolean, default=False)
greek_skip_reason = db.Column(db.String(200), nullable=True)
```

**Migration Required:** Yes (SQLite auto-migration via `db.create_all()`)

---

### 4. Update Execution Manager

**File:** `backend/execution.py`

**Method:** `place_order()`

**Current Signature:**
```python
def place_order(self, symbol, token, side, quantity, price=0, product='INTRADAY'):
```

**Add Greek Metadata Parameter:**
```python
def place_order(self, symbol, token, side, quantity, price=0, product='INTRADAY', greek_metadata=None):
```

**Update TradeInfo Creation:**
```python
new_trade = TradeInfo(
    symbol=base_symbol,
    instrument_token=token,
    trading_symbol=symbol,
    side=side,
    quantity=quantity,
    entry_price=fill_price,
    status='OPEN',
    is_paper=self.is_paper,
    # Phase 2 Greek Metadata
    entry_delta=greek_metadata.get('delta') if greek_metadata else None,
    entry_gamma=greek_metadata.get('gamma') if greek_metadata else None,
    entry_theta=greek_metadata.get('theta') if greek_metadata else None,
    entry_iv=greek_metadata.get('iv') if greek_metadata else None,
    entry_volume=greek_metadata.get('volume') if greek_metadata else None
)
```

---

### 5. Add Configuration Flag

**File:** `backend/config.py`

**Add Toggle:**
```python
class ProductionConfig:
    # ... existing config
    
    # Phase 2: Option Greeks Toggle
    USE_OPTION_GREEKS = True  # Set to False to disable Greek filtering
    GREEKS_HEALTH_CHECK_REQUIRED = True  # Skip trades if health check fails
```

**Purpose:**
- Easy enable/disable of Greek filtering
- Fallback to simple ATM strike if Greeks unavailable
- A/B testing capability

---

## Integration Code Snippets

### Live Engine Integration

**File:** `backend/live_engine.py`

**Location:** Inside `_check_entry_and_place_order()` method

**Before (Current):**
```python
if signal in ['BUY', 'SELL']:
    # Simple ATM Strike
    atm_strike = self.strategy.get_atm_strike(spot_price)
    # ... place order
```

**After (Phase 2):**
```python
if signal in ['BUY', 'SELL']:
    from app import greeks_service
    from config import ProductionConfig
    
    if ProductionConfig.USE_OPTION_GREEKS:
        # Get next expiry
        expiry = greeks_service.get_next_expiry(symbol)
        
        # Health check
        health = greeks_service.validate_greeks_health(symbol, expiry)
        
        if health['status'] != 'OK':
            logger.warning(f"Greeks health check failed: {health.get('error')}")
            if ProductionConfig.GREEKS_HEALTH_CHECK_REQUIRED:
                logger.info("TRADE SKIPPED - Greeks unavailable")
                return
            # Fallback to ATM
            atm_strike = self.strategy.get_atm_strike(spot_price)
            selected_option = None
        else:
            # Select strike using Greeks
            selected_option = greeks_service.select_best_option(
                signal=signal,
                underlying=symbol,
                expiry_date=expiry,
                spot_price=spot_price
            )
            
            if not selected_option:
                logger.warning("No strike matched Greek filters - TRADE SKIPPED")
                return
            
            logger.info(f"Greek-selected strike: {selected_option['symbol']} | "
                       f"Delta: {selected_option['delta']} | "
                       f"Volume: {selected_option['volume']}")
        
        # Use selected option
        if selected_option:
            trading_symbol = selected_option['symbol']
            token = selected_option['token']
            greek_metadata = {
                'delta': selected_option['delta'],
                'gamma': selected_option['gamma'],
                'theta': selected_option['theta'],
                'iv': selected_option['iv'],
                'volume': selected_option['volume']
            }
        else:
            # Fallback ATM logic
            trading_symbol = f"{symbol}{expiry}{atm_strike}CE" if signal == 'BUY' else f"{symbol}{expiry}{atm_strike}PE"
            # ... token lookup
            greek_metadata = None
        
        # Place order with Greek metadata
        self.execution_manager.place_order(
            symbol=trading_symbol,
            token=token,
            side='BUY',
            quantity=50,
            greek_metadata=greek_metadata
        )
    else:
        # Original logic (no Greeks)
        atm_strike = self.strategy.get_atm_strike(spot_price)
        # ... existing code
```

---

## Testing Strategy

### Phase 2 Testing Checklist

1. **Unit Tests**
   - [x] `select_best_option()` returns valid strike
   - [x] `select_best_option()` returns None when no match
   - [ ] Greek filters correctly applied
   - [ ] Fallback to ATM when Greeks disabled

2. **Integration Tests**
   - [ ] Live engine uses selected strike
   - [ ] Greek metadata saved to database
   - [ ] Health check failure skips trade
   - [ ] No regression in existing logic

3. **Live Paper Trading**
   - [ ] Run 1 week in PAPER mode with Greeks enabled
   - [ ] Verify strike selection quality
   - [ ] Compare with vs without Greeks
   - [ ] Monitor skip rate

4. **Production Rollout**
   - [ ] Enable Greek filtering in LIVE mode
   - [ ] Monitor for 2 days
   - [ ] Analyze trade quality improvement
   - [ ] Rollback plan: Set `USE_OPTION_GREEKS = False`

---

## Risk Mitigation

### Risk 1: Angel One Greek API Downtime
**Mitigation:** Health check + fallback to ATM strike

### Risk 2: All Strikes Filtered Out
**Mitigation:** Trade skipped + detailed logging (better than bad strike)

### Risk 3: Performance Degradation
**Mitigation:** 60-second caching + async API calls

### Risk 4: Database Migration Issues
**Mitigation:** Nullable Greek columns + backward compatible

---

## Rollout Timeline

### Week 1: Code Implementation
- [ ] Update `live_engine.py`
- [ ] Update `execution.py`
- [ ] Update `models.py`
- [ ] Add config flags

### Week 2: Testing
- [ ] Paper trading with Greeks enabled
- [ ] Log analysis
- [ ] Performance benchmarking

### Week 3: Production
- [ ] Enable in LIVE mode (small position)
- [ ] Monitor closely
- [ ] Gather 1 week of data

### Week 4: Analysis & Optimization
- [ ] Compare Greek-filtered vs ATM trades
- [ ] Adjust filters if needed
- [ ] Document results

---

## Success Metrics

**Primary:**
- Trade quality improves (better Delta alignment)
- Win rate maintained or improved
- Skip rate < 30% (enough liquidity at target Delta)

**Secondary:**
- No increase in slippage
- No API rate limit issues
- Clean logs and error handling

---

## Phase 3 Preview: Backtest Integration

**Challenge:** Historical Greek data not available from Angel One

**Potential Solutions:**
1. Use Black-Scholes model to estimate historical Greeks
2. Use historical option chain data + Greek calculation
3. Backtest without Greeks (conservative baseline)

**Decision:** Deferred to Phase 3 after live validation

---

## Summary

**Phase 2 Scope:**
- ✅ Live trading integration
- ✅ Greek-based strike selection
- ✅ Health check enforcement
- ✅ Fallback mechanisms
- ✅ Comprehensive logging
- ❌ Backtest integration (Phase 3)

**Code Changed:**
- `live_engine.py` (add Greek selection)
- `execution.py` (add Greek metadata param)
- `models.py` (add Greek columns)
- `config.py` (add toggles)

**Code Protected:**
- `strategy_engine.py` (NO CHANGES)
- Entry/exit logic (NO CHANGES)
- Indicator calculations (NO CHANGES)

---

## Ready for Implementation?

Phase 1 is complete and tested.  
Phase 2 code snippets are ready.  
Waiting for approval to proceed with Phase 2 integration.
