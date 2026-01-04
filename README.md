# AlgoTrading System

A production-grade Algo Trading System for Angel One, featuring a Flask Backend and React Dashboard.

## 🚀 Features
- **Live Strategy Engine**: Supertrend + RSI + Volume logic.
- **Option Greeks & PCR**: Real-time integration for strike selection and filtering.
- **Dashbaord**: Real-time signals, positions, and P&L monitoring.
- **Backtesting**: Built-in engine to test strategies on historical data.
- **Telegram Alerts**: Instant notifications for Entry, Exit, and Errors.

---

## 🛠️ Prerequisites
1. **Python 3.9+** Installed.
2. **Node.js 16+** Installed.
3. **Angel One Account** (API Key, Client ID, PIN, TOTP Key).
4. **Telegram Bot** (Token & Chat ID).

---

## 📥 Installation

### 1. Backend Setup
Navigate to the `backend` folder and set up Python:

```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

**Configuration**:
Create a `.env` file in the `backend/` directory with your credentials:
```ini
ANGEL_API_KEY=your_api_key
ANGEL_CLIENT_ID=your_client_id
ANGEL_PIN=1234
ANGEL_TOTP_KEY=your_totp_secret

TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id

FLASK_SECRET_KEY=supersecretkey
```

### 2. Frontend Setup
Navigate to the `frontend` folder and install dependencies:

```bash
cd frontend
npm install
```

---

## ▶️ How to Run

### Option A: One-Click Script (Windows)
Double-click the `start_system.bat` file in the root directory. This will launch both the Backend and Frontend in separate windows.

### Option B: Manual Start

**Terminal 1 (Backend):**
```bash
cd backend
venv\Scripts\activate
python app.py
```
*Server runs at: http://localhost:5000*

**Terminal 2 (Frontend):**
```bash
cd frontend
npm start
```
*Dashboard runs at: http://localhost:3000*

---

## 📊 Usage

1. **Login**: Open the dashboard and log in (Auto-login if credentials are in `.env`).
2. **Select Mode**: Toggle between **PAPER** (Simulated) and **LIVE** (Real Money) mode in the top right.
3. **Wait for Signals**: The system automatically scans NIFTY/BANKNIFTY.
4. **Monitor**: View live signals, trades, and Greeks on the dashboard.

---

## 🛡️ Safety Mechanisms
- **Fail-Safe**: Trading continues even if Greeks/PCR APIs fail.
- **Risk Management**: Hard Stop Loss, Trailing SL, and Max Daily Trades limit.
