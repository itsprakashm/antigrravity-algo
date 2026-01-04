"""
WebSocket Price Feed Diagnostic Script
Run this to test if WebSocket emissions are working
"""

import requests
import time

API_URL = "http://localhost:5000"

def test_backend():
    print("=" * 60)
    print("WEBSOCKET PRICE FEED DIAGNOSTICS")
    print("=" * 60)
    
    # Test 1: Health Check
    print("\n[1/4] Testing Backend Health...")
    try:
        res = requests.get(f"{API_URL}/health", timeout=5)
        if res.status_code == 200:
            data = res.json()
            print(f"✅ Backend is running")
            print(f"   Mode: {data.get('mode')}")
        else:
            print(f"❌ Backend returned status {res.status_code}")
            return
    except Exception as e:
        print(f"❌ Backend not reachable: {e}")
        print("   → Make sure backend is running: py backend/app.py")
        return
    
    # Test 2: Check Login Status
    print("\n[2/4] Checking Login Status...")
    try:
        res = requests.get(f"{API_URL}/user-profile", timeout=5)
        if res.status_code == 200:
            data = res.json()
            if data.get('success'):
                user = data.get('user', {})
                print(f"✅ Logged in as: {user.get('name', 'Unknown')}")
                print(f"   Client Code: {user.get('clientcode', 'N/A')}")
            else:
                print(f"⚠️  Not logged in")
                print("   → Click 'Login' in frontend or run: POST /login")
        else:
            print(f"⚠️  Not logged in (status {res.status_code})")
    except Exception as e:
        print(f"❌ Login check failed: {e}")
    
    # Test 3: Manual WebSocket Emission Test
    print("\n[3/4] Testing Manual WebSocket Emission...")
    try:
        res = requests.get(f"{API_URL}/test-emit", timeout=5)
        if res.status_code == 200:
            print(f"✅ Test emission sent successfully")
            print(f"   → Check frontend for test prices: 99999.99 and 88888.88")
            print(f"   → Check browser console for 'Price Update Received'")
        else:
            print(f"❌ Test emission failed: {res.status_code}")
    except Exception as e:
        print(f"❌ Test emission error: {e}")
    
    # Test 4: Wait and observe
    print("\n[4/4] Monitoring backend logs...")
    print("   → Watch your backend terminal for:")
    print("      '✓ Emitted NIFTY: <price>'")
    print("      '✓ Emitted BANKNIFTY: <price>'")
    print("\n   If you DON'T see these messages:")
    print("      1. Make sure you're logged in")
    print("      2. Check backend logs for errors")
    print("      3. Verify INSTRUMENTS config is loaded")
    
    print("\n" + "=" * 60)
    print("NEXT STEPS:")
    print("=" * 60)
    print("1. Open browser DevTools (F12) → Console tab")
    print("2. Look for: '📊 Price Update Received'")
    print("3. Check debug footer at bottom of page")
    print("4. If still not working, see WEBSOCKET_DEBUG_GUIDE.md")
    print("=" * 60)

if __name__ == "__main__":
    test_backend()
