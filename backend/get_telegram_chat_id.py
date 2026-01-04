
import requests
import time
from config import Config

def get_chat_id():
    token = Config.TELEGRAM_BOT_TOKEN
    print(f"Using Token: {token}")
    print("1. Send a message 'Hello' to your bot on Telegram.")
    print("2. Waiting for updates...")
    
    url = f"https://api.telegram.org/bot{token}/getUpdates"
    
    for i in range(10):
        try:
            res = requests.get(url)
            data = res.json()
            if data.get('result'):
                # Get most recent message
                chat_id = data['result'][-1]['message']['chat']['id']
                print(f"\n✅ SUCCESS! Your Chat ID is: {chat_id}")
                print("Please update TELEGRAM_CHAT_ID in backend/config.py with this value.")
                return
        except Exception as e:
            pass
        time.sleep(2)
        print(".", end="")
        
    print("\n❌ No messages found. Did you message the bot?")

if __name__ == "__main__":
    get_chat_id()
