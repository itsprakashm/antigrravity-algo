from notifications import send_telegram_message
from config import Config
import logging

# Setup logging to see output
logging.basicConfig(level=logging.INFO)

print(f"Testing Telegram Notification...")
print(f"Bot Token: {Config.TELEGRAM_BOT_TOKEN[:5]}...*****")
print(f"Chat ID: {Config.TELEGRAM_CHAT_ID}")

msg = "🔔 *Test Notification from AlgoProd System*\n\nIf you see this, your Telegram configuration is correct! ✅"

try:
    send_telegram_message(msg)
    print("Function execution complete.")
except Exception as e:
    print(f"Error: {e}")
