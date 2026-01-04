"""
Simple test to diagnose Angel One Option Greek API
"""
import sys
sys.path.insert(0, '.')

from auth_angel import AngelAuth
from option_greeks_service import OptionGreeksService
from config import ProductionConfig

print("=" * 70)
print("ANGEL ONE OPTION GREEKS - DIAGNOSTIC TEST")
print("=" * 70)

# Initialize auth
print("\n1. Initializing Angel One Auth...")
angel_auth = AngelAuth(
    api_key=ProductionConfig.ANGEL_API_KEY,
    client_id=ProductionConfig.ANGEL_CLIENT_ID,
    pin=ProductionConfig.ANGEL_PIN,
    totp_key=ProductionConfig.ANGEL_TOTP_KEY
)

# Check if logged in
print("2. Checking login status...")
smart_api = angel_auth.get_instance()
if hasattr(smart_api, 'access_token') and smart_api.access_token:
    print("   ✅ Logged in successfully")
    print(f"   Access Token: {smart_api.access_token[:20]}...")
else:
    print("   ❌ Not logged in (calling login)...")
    success, msg = angel_auth.login()
    print(f"   Login result: {msg}")

# Initialize Greeks service
print("\n3. Initializing Option Greeks Service...")
greeks_service = OptionGreeksService(angel_auth)
print("   ✅ Service initialized")

# Test expiry calculation
print("\n4. Testing expiry calculation...")
nifty_expiry = greeks_service.get_next_expiry('NIFTY')
print(f"   NIFTY next expiry: {nifty_expiry}")

banknifty_expiry = greeks_service.get_next_expiry('BANKNIFTY')
print(f"   BANKNIFTY next expiry: {banknifty_expiry}")

# Test health check
print("\n5. Testing Greeks Health Check for NIFTY...")
print(f"   Using expiry: {nifty_expiry}")
result = greeks_service.validate_greeks_health('NIFTY', nifty_expiry)

print("\n6. RESULT:")
print("   " + "=" * 60)
if result['status'] == 'OK':
    print("   ✅ STATUS: OK")
    print(f"   Total Strikes: {result['summary']['total_strikes']}")
    print(f"   CE Count: {result['summary']['ce_count']}")
    print(f"   PE Count: {result['summary']['pe_count']}")
    print(f"   Delta Range: {result['summary']['delta_range']}")
    print(f"   IV Range: {result['summary']['iv_range']}")
else:
    print("   ❌ STATUS: ERROR")
    print(f"   Error: {result.get('error', 'Unknown error')}")
    print("\n   POSSIBLE REASONS:")
    print("   - Market is closed (Option Greek API needs live data)")
    print("   - Expiry date incorrect or has passed")
    print("   - Angel One API does not support Greek data endpoint")
    print("   - API rate limit reached")

print("\n" + "=" * 70)
print("DIAGNOSTIC TEST COMPLETE")
print("=" * 70)
