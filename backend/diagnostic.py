"""
Comprehensive System Diagnostic
================================
Run this to verify all components are working after fixes.
"""
import sys
import os
sys.path.append(os.path.dirname(__file__))

import time
from config import Config

print("="*70)
print("🔍 SYSTEM DIAGNOSTIC")
print("="*70)

# 1. Check if angel_tokens.json exists
print("\n1️⃣ Checking Authentication Tokens...")
if os.path.exists("angel_tokens.json"):
    print("   ✅ angel_tokens.json exists")
    import json
    with open("angel_tokens.json", "r") as f:
        tokens = json.load(f)
    if tokens.get("jwtToken"):
        print(f"   ✅ JWT Token present (length: {len(tokens['jwtToken'])})")
    else:
        print("   ❌ No JWT token in file")
else:
    print("   ❌ angel_tokens.json NOT found (needs login)")

# 2. Check environment variables
print("\n2️⃣ Checking Environment Variables...")
required = ['ANGEL_API_KEY', 'ANGEL_CLIENT_ID', 'ANGEL_PIN', 'ANGEL_TOTP_KEY']
all_present = True
for var in required:
    val = os.getenv(var) or getattr(Config, var.replace('ANGEL_', ''), None)
    if val:
        print(f"   ✅ {var}: {'*' * 8}")
    else:
        print(f"   ❌ {var}: MISSING")
        all_present = False

if not all_present:
    print("\n   ⚠️ WARNING: Missing credentials. Login will fail!")

# 3. Test imports
print("\n3️⃣ Testing Critical Imports...")
try:
    from auth_angel import AngelAuth
    print("   ✅ auth_angel")
except Exception as e:
    print(f"   ❌ auth_angel: {e}")

try:
    from live_engine import LiveTradingEngine
    print("   ✅ live_engine")
except Exception as e:
    print(f"   ❌ live_engine: {e}")

try:
    from websocket_price_service import WebSocketPriceService
    print("   ✅ websocket_price_service")
except Exception as e:
    print(f"   ❌ websocket_price_service: {e}")

# 4. Check database
print("\n4️⃣ Checking Database...")
try:
    from app import db, app
    with app.app_context():
        from models import TradeInfo
        count = TradeInfo.query.count()
        print(f"   ✅ Database connected ({count} trades in history)")
except Exception as e:
    print(f"   ❌ Database error: {e}")

# 5. Summary
print("\n" + "="*70)
print("📊 DIAGNOSTIC SUMMARY")
print("="*70)
print("\nIf all checks passed:")
print("  ✅ Run: python app.py")
print("  ✅ Open: http://localhost:5000")
print("  ✅ Look for: '🚀 Application Starting on port 5000...'")
print("\nIf checks failed:")
print("  1. Ensure .env file exists with all credentials")
print("  2. Login via frontend after starting app")
print("  3. Check logs/2026-01-20/app.log for errors")
print("\n" + "="*70)
