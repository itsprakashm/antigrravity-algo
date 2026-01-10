# BACKEND FIXES FOR 503 ERRORS
**Issue**: market-analysis and signal-analysis endpoints returning 503
**Cause**: Service initialization or runtime errors

---

## IDENTIFIED ISSUES

### **1. Missing /health Endpoint**
Frontend expects: `GET /health`
Current: Not implemented

**Fix**: Add health endpoint

### **2. Missing /set-mode Endpoint**
Frontend expects: `POST /set-mode`
Current: Not implemented

**Fix**: Add mode switching endpoint

### **3. Service Dependencies**
market_analysis_service and signal_analysis_service may have:
- Import errors
- Missing dependencies
- Runtime initialization issues

---

## BACKEND ENDPOINTS REQUIRED BY FRONTEND

### **Currently Working** ✅:
```
GET /health/vix          → VIX data
GET /health/pcr          → PCR data
GET /positions           → Active positions
GET /user-profile        → User info
```

### **Returning 503** ❌:
```
GET /market-analysis/NIFTY       → 503
GET /market-analysis/BANKNIFTY   → 503
GET /signal-analysis/NIFTY       → 503
GET /signal-analysis/BANKNIFTY   → 503
```

### **Missing** ❌:
```
GET /health                      → Not implemented
POST /set-mode                   → Not implemented
```

---

## FIXES REQUIRED

### **Fix 1: Add /health Endpoint**

Add to `backend/app.py`:

```python
@app.route('/health', methods=['GET'])
def system_health():
    """
    Get system health status
    
    Returns:
        {
            'status': 'OK',
            'mode': 'PAPER' | 'LIVE',
            'ws_connected': bool,
            'backend_connected': True
        }
    """
    try:
        # Check WebSocket status
        ws_connected = ws_price_service.is_connected() if hasattr(ws_price_service, 'is_connected') else True
        
        # Get current mode
        current_mode = execution_manager.is_paper
        
        return jsonify({
            'status': 'OK',
            'mode': 'PAPER' if current_mode else 'LIVE',
            'ws_connected': ws_connected,
            'backend_connected': True
        }), 200
    except Exception as e:
        logger.error(f"Health check error: {e}")
        return jsonify({
            'status': 'ERROR',
            'mode': 'UNKNOWN',
            'ws_connected': False,
            'backend_connected': True
        }), 500
```

### **Fix 2: Add /set-mode Endpoint**

Add to `backend/app.py`:

```python
@app.route('/set-mode', methods=['POST'])
def set_trading_mode():
    """
    Switch between PAPER and LIVE trading modes
    
    Body:
        {
            'mode': 'PAPER' | 'LIVE'
        }
    
    Returns:
        {
            'status': 'OK',
            'mode': 'PAPER' | 'LIVE'
        }
    """
    try:
        data = request.get_json()
        mode = data.get('mode', 'PAPER').upper()
        
        if mode not in ['PAPER', 'LIVE']:
            return jsonify({'status': 'ERROR', 'error': 'Invalid mode'}), 400
        
        # Update execution manager
        execution_manager.is_paper = (mode == 'PAPER')
        
        logger.info(f"Trading mode switched to: {mode}")
        
        return jsonify({
            'status': 'OK',
            'mode': mode
        }), 200
    except Exception as e:
        logger.error(f"Mode switch error: {e}")
        return jsonify({'status': 'ERROR', 'error': str(e)}), 500
```

### **Fix 3: Debug market_analysis_service**

The service is likely failing because:

**Issue A**: `instrument_resolver` might not be available in app.py context

**Solution**: Pass instrument_resolver properly or use alternative method:

```python
# In app.py, when calling market_analysis_service.get_market_analysis()
# The service needs the futures token

# Instead of relying on service to get token, pass it:
@app.route('/market-analysis/<symbol>', methods=['GET'])
def get_market_analysis(symbol):
    try:
        symbol = symbol.upper()
        
        if symbol not in ['NIFTY', 'BANKNIFTY']:
            return jsonify({'status': 'ERROR', 'error': 'Invalid symbol'}), 400
        
        # Get futures token BEFORE calling service
        try:
            fut_token = instrument_resolver.get_futures_token(symbol)
        except Exception as e:
            logger.error(f"Could not get futures token for {symbol}: {e}")
            # Fallback: use WebSocket service
            fut_token = ws_price_service.futures_tokens.get(symbol)
        
        if not fut_token:
            return jsonify({'status': 'ERROR', 'error': 'Futures token not found'}), 404
        
        # Call service with token
        result = market_analysis_service.get_market_analysis(symbol, fut_token)
        
        if result.get('status') == 'OK':
            return jsonify(result), 200
        else:
            # Log the actual error
            logger.error(f"Market analysis service error: {result}")
            return jsonify(result), 503
            
    except Exception as e:
        logger.error(f"Market analysis endpoint error: {e}", exc_info=True)
        return jsonify({'status': 'ERROR', 'error': str(e)}), 500
```

**Issue B**: Historical service might be failing

**Solution**: Add error handling in market_analysis_service:

```python
# In market_analysis_service.py _calculate_pivot_points_from_history()

try:
    df = self.historical_service.get_candles(...)
    if df is None or len(df) < 2:
        logger.warning(f"Insufficient historical data for {symbol}, using fallback")
        return self._fallback_pivot_points(current_price)
except Exception as e:
    logger.error(f"Historical data fetch failed: {e}")
    return self._fallback_pivot_points(current_price)
```

### **Fix 4: Debug signal_analysis_service**

Similar issues - add comprehensive error handling:

```python
# In signal_analysis_service.py get_signal_analysis()

try:
    # Get data
    df_5m = self.historical_service.get_candles(...)
    if df_5m is None:
        logger.error("5m candles fetch failed")
        return {'status': 'ERROR', 'error': '5m data unavailable'}
    
    # Calculate indicators
    df_5m = self.strategy.calculate_indicators(df_5m)
    
except Exception as e:
    logger.error(f"Signal analysis error: {e}", exc_info=True)
    return {'status': 'ERROR', 'error': str(e)}
```

---

## QUICK FIX: Graceful Degradation

If services are failing, have endpoints return mock data temporarily:

```python
@app.route('/market-analysis/<symbol>', methods=['GET'])
def get_market_analysis(symbol):
    try:
        # Try real service first
        fut_token = ws_price_service.futures_tokens.get(symbol)
        if fut_token:
            result = market_analysis_service.get_market_analysis(symbol, fut_token)
            if result.get('status') == 'OK':
                return jsonify(result), 200
        
        # Fallback: Return minimal valid data
        current_price = ws_price_service.get_price(fut_token) if fut_token else 0
        
        return jsonify({
            'status': 'OK',
            'symbol': symbol,
            'fut_price': current_price,
            'spot_price': current_price,
            'trend': 'NEUTRAL',
            'support_resistance': {
                'r2': current_price * 1.02,
                'r1': current_price * 1.01,
                'pp': current_price,
                's1': current_price * 0.99,
                's2': current_price * 0.98,
                'source': 'FALLBACK'
            },
            'atm_strike': round(current_price / 50) * 50 if symbol == 'NIFTY' else round(current_price / 100) * 100,
            'timestamp': datetime.now().isoformat()
        }), 200
        
    except Exception as e:
        logger.error(f"Market analysis error: {e}")
        return jsonify({'status': 'ERROR', 'error': str(e)}), 500
```

---

## TESTING STEPS

### **1. Check if endpoints exist**:
```bash
curl http://localhost:5000/health
curl http://localhost:5000/market-analysis/NIFTY
curl http://localhost:5000/signal-analysis/NIFTY
curl -X POST http://localhost:5000/set-mode -H "Content-Type: application/json" -d '{"mode":"PAPER"}'
```

### **2. Check backend logs**:
```bash
# Look for actual error messages
grep -A 5 "ERROR" backend/logs/app.log
grep -A 5 "503" backend/logs/app.log
grep -A 5 "market-analysis" backend/logs/app.log
```

### **3. Test service directly in Python**:
```python
# In backend directory
from market_analysis_service import MarketAnalysisService
from websocket_price_service import WebSocketPriceService
# ... etc

# Try to instantiate
service = MarketAnalysisService(...)
result = service.get_market_analysis('NIFTY', 'some_token')
print(result)
```

---

## PRIORITY FIXES

**Highest Priority** (Frontend is broken without these):
1. ✅ Add `/health` endpoint - Frontend needs this immediately
2. ✅ Add `/set-mode` endpoint - Users can't switch modes
3. ✅ Fix 503 errors - Add error logging to see actual issue

**Medium Priority**:
4. Fix market_analysis_service issues
5. Fix signal_analysis_service issues

**Low Priority**:
6. Optimize performance
7. Add caching

---

## IMMEDIATE ACTION

**Step 1**: Add missing endpoints to app.py (health, set-mode)
**Step 2**: Add detailed error logging to failing endpoints
**Step 3**: Check backend console for actual error messages
**Step 4**: Fix root cause based on error logs

---

**Status**: Analysis complete, awaiting backend logs to pinpoint exact issue
