# WebSocket Price Feed Debugging Guide

## Issue
NIFTY and BANKNIFTY prices are not showing in the frontend via WebSocket.

## Root Causes & Solutions

### 1. **Backend Logging Was Too Quiet**
**Problem:** Price emissions were logged at `DEBUG` level, but logging was set to `INFO`.
**Fix Applied:** ✅ Changed emission logs to `INFO` level in `app.py`

### 2. **Ticker Thread Dependency**
**Problem:** The ticker thread waits for login before starting to emit prices.
**Check:** Ensure you're logged in via the frontend or backend.

### 3. **WebSocket Connection Issues**
**Problem:** Frontend might not be properly connecting to the WebSocket server.
**Fix Applied:** ✅ Enhanced frontend connection handling with better error logging

## Diagnostic Steps

### Step 1: Check Backend Logs
When the backend is running, you should see:
```
✅ Client Connected to WebSocket - SID: <socket_id>
✓ Emitted NIFTY: 26328.5
✓ Emitted BANKNIFTY: 60150.95
```

If you DON'T see "Emitted" messages:
- Check if you're logged in (ticker waits for login)
- Check if INSTRUMENTS are loaded in config
- Look for error messages in the ticker thread

### Step 2: Test Manual Emission
Open a new terminal and run:
```powershell
# Test if WebSocket can emit at all
Invoke-RestMethod -Uri http://localhost:5000/test-emit
```

This will emit test prices (99999.99 and 88888.88). Check:
1. Backend logs for "Test emissions sent"
2. Frontend debug footer should show these test values
3. Browser console should log "📊 Price Update Received"

### Step 3: Check Browser Console
Open browser DevTools (F12) → Console tab

**Expected logs:**
```
🔌 Initializing WebSocket connection...
✅ WS Connected - Socket ID: <id>
📊 Price Update Received: {symbol: 'NIFTY', price: 26328.5}
Updating NIFTY: 26328.5
Updated prices state: {NIFTY: 26328.5, BANKNIFTY: 0}
```

**If you see connection errors:**
- Check if backend is running on port 5000
- Check for CORS errors
- Try hard refresh (Ctrl+Shift+R)

### Step 4: Check Debug Footer
At the bottom of the frontend page, you should see:
```
STATUS: CONNECTED | SOCKET: ✓ <socket_id> | NIFTY: 26328.5 | BANKNIFTY: 60150.95
```

If it shows:
- `SOCKET: ✗ DISCONNECTED` → WebSocket not connected
- `NIFTY: 0` → Not receiving price updates

## Common Issues & Fixes

### Issue: "Ticker Thread Started - Waiting for Login..."
**Cause:** Not logged in yet
**Fix:** 
1. Click "Login" button in frontend
2. Or run: `Invoke-RestMethod -Method POST -Uri http://localhost:5000/login`

### Issue: WebSocket shows "transport error"
**Cause:** Backend not running or port blocked
**Fix:**
1. Ensure backend is running: `py backend/app.py`
2. Check port 5000 is not blocked by firewall
3. Try accessing http://localhost:5000/health

### Issue: Prices show 0 but backend logs show emissions
**Cause:** Frontend state not updating
**Fix:**
1. Check browser console for React errors
2. Hard refresh the page (Ctrl+Shift+R)
3. Clear browser cache

### Issue: "NIFTY Data Empty" or "BN Ticker Fail"
**Cause:** Angel One API call failing
**Fix:**
1. Check if you're logged in
2. Verify token values in config.py are correct
3. Check Angel One API status

## Testing Checklist

- [ ] Backend running on port 5000
- [ ] Frontend running (npm start)
- [ ] Logged in successfully
- [ ] Backend logs show "✓ Emitted NIFTY"
- [ ] Browser console shows "📊 Price Update Received"
- [ ] Debug footer shows socket connected
- [ ] Prices updating in header

## Quick Test Commands

```powershell
# 1. Check backend health
Invoke-RestMethod -Uri http://localhost:5000/health

# 2. Test WebSocket emission
Invoke-RestMethod -Uri http://localhost:5000/test-emit

# 3. Check user profile (verifies login)
Invoke-RestMethod -Uri http://localhost:5000/user-profile

# 4. Manual login (if needed)
Invoke-RestMethod -Method POST -Uri http://localhost:5000/login
```

## Expected Flow

1. **Backend starts** → Ticker thread starts → Waits for login
2. **User logs in** → Angel One authenticated → Ticker becomes active
3. **Every 1 second** → Backend fetches LTP → Emits via WebSocket
4. **Frontend receives** → Updates React state → UI shows new price

## Still Not Working?

If prices still don't show after all checks:

1. **Restart both servers:**
   ```powershell
   # Stop both (Ctrl+C)
   # Start backend
   cd backend
   py app.py
   
   # In new terminal, start frontend
   cd frontend
   npm start
   ```

2. **Check the actual WebSocket connection in browser:**
   - F12 → Network tab → WS filter
   - Should see a WebSocket connection to localhost:5000
   - Check frames for price_update messages

3. **Enable verbose logging:**
   In `backend/app.py`, change line 16:
   ```python
   logging.basicConfig(level=logging.DEBUG, format='%(asctime)s [%(levelname)s] %(message)s')
   ```

4. **Check if SocketIO versions match:**
   - Backend: `flask-socketio`
   - Frontend: `socket.io-client`
   - They should be compatible versions
