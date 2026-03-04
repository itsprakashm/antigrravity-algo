
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Database
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'sqlite:///prod_trading.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Angel One
    ANGEL_API_KEY = os.getenv('ANGEL_API_KEY')
    ANGEL_CLIENT_ID = os.getenv('ANGEL_CLIENT_ID')
    ANGEL_PIN = os.getenv('ANGEL_PIN')
    ANGEL_TOTP_KEY = os.getenv('ANGEL_TOTP_KEY')
    
    # App Settings
    SECRET_KEY = os.getenv('SECRET_KEY', 'super-secret-production-key')
    ENV = os.getenv('FLASK_ENV', 'production')
    
    # Telegram Notifications (SECURITY: Use environment variables)
    TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
    TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID')
    
    # Trading Config (Risk Management - Configurable via .env)
    MAX_TRADES_PER_DAY = int(os.getenv('MAX_TRADES_PER_DAY', '3'))
    MAX_LOSS_PER_DAY = float(os.getenv('MAX_LOSS_PER_DAY', '5000'))  # INR
    RISK_PER_TRADE = float(os.getenv('RISK_PER_TRADE', '4000'))  # INR
    MIN_CONFIDENCE_THRESHOLD = int(os.getenv('MIN_CONFIDENCE_THRESHOLD', '50'))  # 0-100, reads from .env
    FORCE_PAPER_MODE = os.getenv('FORCE_PAPER_MODE', 'true').lower() == 'true'
    
    # Instruments
    INSTRUMENTS = {
        'NIFTY': {'token': '99926000', 'exchange': 'NSE', 'lot_size': 50, 'strike_step': 50},
        'BANKNIFTY': {'token': '99926009', 'exchange': 'NSE', 'lot_size': 15, 'strike_step': 100}
    }

class ProductionConfig(Config):
    DEBUG = False

class DevelopmentConfig(Config):
    DEBUG = True

# MySQL Configuration for Advanced Analytics
MYSQL_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'database': 'algo_trading',
    'user': 'root',
    'password': ''  # Empty password for default XAMPP setup
}
