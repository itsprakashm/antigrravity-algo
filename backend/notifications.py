
import requests
import logging
from config import Config

logger = logging.getLogger(__name__)

def send_telegram_message(message):
    """
    Sends a message to the configured Telegram chat.
    """
    try:
        token = Config.TELEGRAM_BOT_TOKEN
        chat_id = Config.TELEGRAM_CHAT_ID
        
        if not token or not chat_id:
            logger.warning("Telegram credentials not configured. Skipping notification.")
            return

        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "Markdown"
        }
        
        response = requests.post(url, json=payload, timeout=5)
        if response.status_code != 200:
            logger.error(f"Telegram Send Failed: {response.text}")
        else:
            logger.info("Telegram Notification Sent")
            
    except Exception as e:
        logger.error(f"Telegram Error: {e}")

def notify_order_filled(symbol, side, quantity, price, status):
    """
    Formats and sends an order fill notification.
    """
    emoji = "🟢" if side == "BUY" else "🔴"
    msg = (f"{emoji} *ORDER FILLED*\n"
           f"Symbol: `{symbol}`\n"
           f"Side: {side}\n"
           f"Qty: {quantity}\n"
           f"Price: ₹{price}\n"
           f"Status: {status}")
    send_telegram_message(msg)
