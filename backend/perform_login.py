import os
import sys
import logging
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("StandaloneLogin")

# Add current directory to path to import backend modules
sys.path.append(os.getcwd())

try:
    from config import Config
    from auth_angel import AngelAuth
except ImportError as e:
    logger.error(f"Failed to import backend modules: {e}")
    sys.exit(1)

def perform_login():
    logger.info("="*60)
    logger.info("🔐 STARTING STANDALONE ANGEL ONE LOGIN")
    logger.info("="*60)

    # Validate Creds
    if not all([Config.ANGEL_API_KEY, Config.ANGEL_CLIENT_ID, Config.ANGEL_PIN, Config.ANGEL_TOTP_KEY]):
        logger.error("❌ Credentials missing in config.py or environment variables!")
        return False

    # Initialize Auth
    auth = AngelAuth(Config.ANGEL_API_KEY, Config.ANGEL_CLIENT_ID, Config.ANGEL_PIN, Config.ANGEL_TOTP_KEY)
    
    # Attempt Login
    # This method automatically checks for existing valid token in angel_tokens.json
    # If valid, it returns True. If invalid/expired, it performs fresh login.
    logger.info("Attempting authentication...")
    success, msg = auth.login()
    
    if success:
        logger.info(f"✅ LOGIN SUCCESS: {msg}")
        logger.info("Session token saved to 'angel_tokens.json'")
        return True
    else:
        logger.error(f"❌ LOGIN FAILED: {msg}")
        return False

if __name__ == "__main__":
    if perform_login():
        sys.exit(0)
    else:
        sys.exit(1)
