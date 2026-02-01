
from auth_angel import AngelAuth
from config import Config
import logging

logging.basicConfig(level=logging.INFO)

print("Refreshing Tokens...")
try:
    auth = AngelAuth(
        Config.ANGEL_API_KEY,
        Config.ANGEL_CLIENT_ID,
        Config.ANGEL_PIN,
        Config.ANGEL_TOTP_KEY
    )
    if auth.login():
        print("✅ Login Successful! Tokens refreshed.")
    else:
        print("❌ Login Failed.")
except Exception as e:
    print(f"❌ Error during login: {e}")
