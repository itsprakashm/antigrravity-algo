
from datetime import datetime, timedelta

def get_next_thursday(current_date):
    """Find next Thursday from given date"""
    days_ahead = 3 - current_date.weekday()
    if days_ahead <= 0: 
        days_ahead += 7
    return current_date + timedelta(days=days_ahead)

def generate_trading_symbol(symbol, expiry_date, strike, option_type):
    """
    Format: NIFTY02JAN2523000CE (Example)
    Angel One format varies. 
    Usually: {SYMBOL}{DD}{MON}{YY}{STRIKE}{CE/PE}
    Example: NIFTY 23 MAY 2025 CE -> NIFTY23MAY2523000CE
    """
    dd = expiry_date.strftime('%d')
    mon = expiry_date.strftime('%b').upper()
    yy = expiry_date.strftime('%y')
    return f"{symbol}{dd}{mon}{yy}{int(strike)}{option_type}"
