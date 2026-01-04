# API ENDPOINTS DOCUMENTATION & DEBUG REFERENCE

## Base URL
```
http://localhost:5000
```

## Authentication Endpoints

### 1. Login
**Endpoint:** `POST /login`
**Request Body:** `{}` (empty)
**Response:**
```json
{
  "success": true,
  "message": "Login Successful" | "Logged in via Cache"
}
```
**Error Response:**
```json
{
  "success": false,
  "message": "Error message"
}
```

### 2. Get User Profile
**Endpoint:** `GET /user-profile`
**Request:** None
**Response:**
```json
{
  "success": true,
  "user": {
    "name": "User Name",
    "email": "user@example.com",
    "clientcode": "M110352",
    "exchanges": ["NSE", "NFO", "BSE"],
    "products": ["INTRADAY", "DELIVERY"]
  }
}
```
**Error Response:**
```json
{
  "success": false,
  "message": "Not logged in"
}
```

## System Endpoints

### 3. Health Check
**Endpoint:** `GET /health`
**Response:**
```json
{
  "status": "ok",
  "mode": "PAPER" | "LIVE"
}
```

### 4. Download Instrument Tokens
**Endpoint:** `POST /download-tokens`
**Request Body:** `{}` (empty)
**Response:**
```json
{
  "success": true,
  "message": "Updated Successfully"
}
```

## Trading Endpoints

### 5. Get Trades
**Endpoint:** `GET /trades`
**Response:**
```json
{
  "trades": [
    {
      "id": 1,
      "date": "2026-01-04",
      "time": "2026-01-04T09:30:00",
      "symbol": "NIFTY26000CE",
      "side": "BUY",
      "entry": 150.50,
      "exit": 165.75,
      "pnl": 762.50,
      "status": "CLOSED",
      "reason": "Target Hit"
    }
  ]
}
```

### 6. Set Trading Mode
**Endpoint:** `POST /set-mode`
**Request Body:**
```json
{
  "mode": "PAPER" | "LIVE"
}
```
**Response:**
```json
{
  "success": true,
  "mode": "PAPER"
}
```

## Backtest Endpoints

### 7. Run Backtest
**Endpoint:** `POST /backtest`
**Request Body:**
```json
{
  "start_date": "2025-01-01",
  "end_date": "2025-01-05",
  "symbol": "NIFTY" | "BANKNIFTY"
}
```
**Success Response:**
```json
{
  "trades": [
    {
      "date": "2025-01-02",
      "time": "2025-01-02T10:15:00",
      "symbol": "NIFTY",
      "side": "BUY",
      "entry": 23500.50,
      "exit": 23550.75,
      "pnl": 2512.50,
      "reason": "Trailing SL"
    }
  ],
  "symbol": "NIFTY",
  "token": "12345",
  "count": 3
}
```
**Error Response:**
```json
{
  "error": "Invalid Symbol or Token Not Found",
  "symbol": "NIFTY"
}
```

## WebSocket Events

### Connection
**Event:** `connect`
**Emitted by:** Client
**Server Response:** `status` event with `{"msg": "Connected"}`

### Price Updates
**Event:** `price_update`
**Emitted by:** Server (every 1 second)
**Data:**
```json
{
  "symbol": "NIFTY" | "BANKNIFTY",
  "price": 26328.50
}
```

## Angel One API Calls (Logged)

### LTP Data
**API:** `ltpData`
**Request:**
```json
{
  "exchange": "NSE",
  "symbol": "NIFTY",
  "token": "99926000"
}
```
**Response:**
```json
{
  "status": true,
  "message": "SUCCESS",
  "data": {
    "exchange": "NSE",
    "tradingsymbol": "NIFTY",
    "symboltoken": "99926000",
    "ltp": 26328.50
  }
}
```

### Historical Candle Data
**API:** `getCandleData`
**Request:**
```json
{
  "exchange": "NFO",
  "symboltoken": "12345",
  "interval": "FIVE_MINUTE" | "FIFTEEN_MINUTE" | "THREE_MINUTE",
  "fromdate": "2026-01-01 09:15",
  "todate": "2026-01-04 15:30"
}
```
**Response:**
```json
{
  "status": true,
  "message": "SUCCESS",
  "data": [
    ["2026-01-04 09:15:00", 26300.00, 26350.00, 26280.00, 26340.00, 125000],
    ["2026-01-04 09:20:00", 26340.00, 26360.00, 26320.00, 26350.00, 98000]
  ]
}
```

### Get Profile
**API:** `getProfile`
**Request:**
```json
{
  "refreshToken": "eyJhbGciOiJIUzUxMiJ9..."
}
```
**Response:**
```json
{
  "status": true,
  "message": "SUCCESS",
  "data": {
    "clientcode": "M110352",
    "name": "USER NAME",
    "email": "user@example.com",
    "mobileno": "9876543210",
    "exchanges": ["NSE", "NFO", "BSE"],
    "products": ["INTRADAY", "DELIVERY", "MARGIN"],
    "lastlogintime": "04 Jan 2026 14:30:00"
  }
}
```

## Common Error Responses

### Invalid Token (AG8001)
```json
{
  "success": false,
  "message": "Invalid Token",
  "errorCode": "AG8001",
  "data": ""
}
```

### Internal Server Error
```json
{
  "error": "Internal Server Error",
  "details": "Error message details"
}
```

## Debug Log Files

### 1. api_responses.log
Contains all Flask API endpoint calls with request/response data

### 2. angel_api_responses.log
Contains all Angel One API calls with request/response data

### 3. app.log
Contains general application logs including:
- Login attempts
- Ticker updates
- Trading engine activity
- Error messages

## Testing Commands (PowerShell)

### Login
```powershell
Invoke-RestMethod -Method POST -Uri http://localhost:5000/login -Body '{}' -ContentType "application/json"
```

### Get Profile
```powershell
Invoke-RestMethod -Method GET -Uri http://localhost:5000/user-profile
```

### Run Backtest
```powershell
Invoke-RestMethod -Method POST -Uri http://localhost:5000/backtest -Body '{"start_date": "2025-01-01", "end_date": "2025-01-05", "symbol": "NIFTY"}' -ContentType "application/json"
```

### Download Tokens
```powershell
Invoke-RestMethod -Method POST -Uri http://localhost:5000/download-tokens
```

## Troubleshooting

### Prices Not Showing
1. Check if logged in: `GET /user-profile`
2. Check WebSocket connection in browser console
3. Verify ticker logs show: `✓ Emitted NIFTY: <price>`
4. Check `angel_api_responses.log` for ltpData calls

### Backtest Returns 0 Trades
1. Check logs for "Backtest Request" message
2. Verify futures token was found: "Found Futures Token: <token>"
3. Check if date range has valid market days
4. Verify InstrumentMaster has data: `POST /download-tokens`

### Login Fails
1. Check `.env` file has correct credentials
2. Verify TOTP key is correct
3. Check `app.log` for "Invalid Token" errors
4. Try clearing cache: delete `angel_auth_cache.json`
