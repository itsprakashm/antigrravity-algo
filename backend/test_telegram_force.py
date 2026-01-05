import requests
from config import Config
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)

# Hardcoded ID from your request
TARGET_CHAT_ID = "-1002812331845"
TOKEN = Config.TELEGRAM_BOT_TOKEN

print(f"Testing Telegram Notification to {TARGET_CHAT_ID}...")

msg = "🔔 *Test Notification to NEW Group*\n\nIf you see this, the Bot can post to the group! ✅"

url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
payload = {
    "chat_id": TARGET_CHAT_ID,
    "text": msg,
    "parse_mode": "Markdown"
}

try:
    response = requests.post(url, json=payload, timeout=5)
    if response.status_code == 200:
        print("✅ SUCCESS! Message sent to new Group ID.")
    else:
        print(f"❌ FAILED. HTTP {response.status_code}: {response.text}")
        print("\nPossible reasons:\n1. Bot is not added to the group.\n2. Bot is not an Admin (if required).\n3. ID is incorrect.")
except Exception as e:
    print(f"Error: {e}")
