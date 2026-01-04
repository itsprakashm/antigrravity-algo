
# AlgoTrading Production System

## 1. Architecture
- **Backend**: Python Flask (Port 5000).
- **Database**: SQLite (`prod_trading.db`).
- **Frontend**: React (Port 3000).
- **Authentication**: Angel One SmartAPI with robust token caching.

## 2. Setup

### Backend
1. Go to `prod_system/backend`.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   (Note: `pandas_ta` was removed due to installation issues; indicators are calculated manually).
3. Update `.env` or `config.py` with your Angel One credentials if not using environment variables.
4. Run server:
   ```bash
   python app.py
   ```

### Frontend
1. Go to `prod_system/frontend`.
2. Install dependencies (First time only):
   ```bash
   npm install
   ```
3. Start UI:
   ```bash
   npm start
   ```

## 3. Features
- **Modes**: Toggle between PAPER and LIVE modes in the UI/API.
- **Backtesting**: Daily automated backtests with **Trade Parity** (same logic as live). report saved to DB.
- **Risk Control**: 
  - Max Trades Per Day Enforcement.
  - Volatility Filter (ATR).
  - Time-based entries (09:30 - 14:30) and exits (15:30).
- **Execution Logic**: 
  - **Safe Order Placement**: Verifies fills before recording entry price.
  - **Dynamic Strike Selection**: Automatically picks ATM strikes from DB.
- **Instrument Master**: 
  - SQL-based high-performance lookup.
  - One-click daily download via UI.

## 4. API Endpoints
- `GET /health`: Check connectivity and current mode.
- `POST /login`: Authenticate with Angel One.
- `POST /backtest`: Run historical tests.
  - Body: `{"symbol": "NIFTY", "start_date": "2025-01-01", "end_date": "2025-01-07"}`
- `POST /set-mode`: Switch modes.
  - Body: `{"mode": "LIVE"}`
- `POST /download-tokens`: Update Instrument Master to DB.

## 5. Critical Notes for Production
- **Live Trading Loop**: Runs automatically in background after Login.
- **Database**: Uses SQLite (`prod_trading.db`). `instrument_master` table is populated via the "Scrip Master" button. **You must click this once per day** before trading.
- **Safety**: System will not trade if Volatility is too low (ATR check).
