
from notifications import send_telegram_message

if __name__ == "__main__":
    print("Testing Telegram Notification...")
    success = send_telegram_message("🔔 <b>System Test</b>: Algo Trading Bot is Connected!")
    if success:
        print("✅ Message sent successfully!")
    else:
        print("❌ Failed to send message.")
