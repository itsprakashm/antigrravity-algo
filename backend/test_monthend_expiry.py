"""
Test Script: Login and fetch NIFTY Month-End Greeks (29JAN2026)
"""
import requests
import json
import time

BASE_URL = "http://localhost:5000"
# NIFTY Expiry test
EXPIRY = "27JAN2026"  
UNDERLYING = "NIFTY"

print("=" * 70)
print(f"TEST: LOGIN + {UNDERLYING} MONTH-END GREEKS ({EXPIRY})")
print("=" * 70)

# 1. Login
print("\n[STEP 1] Logging in to Angel One...")
try:
    response = requests.post(f"{BASE_URL}/login", timeout=30)
    print(f"HTTP Status: {response.status_code}")
    
    if response.status_code == 200:
        print("✅ Login Successful")
        print(f"Message: {response.json().get('message')}")
    else:
        print(f"❌ Login Failed: {response.text}")
        # Proceeding anyway as session might be active
        
except Exception as e:
    print(f"❌ Login Request Failed: {e}")

# 2. Fetch Greeks
print(f"\n[STEP 2] Fetching Greeks for {UNDERLYING} Expiry: {EXPIRY}...")
try:
    url = f"{BASE_URL}/health/option-greeks"
    params = {
        "underlying": UNDERLYING,
        "expiry": EXPIRY
    }
    
    print(f"Request: GET {url}")
    print(f"Params: {params}")
    
    response = requests.get(url, params=params, timeout=15)
    
    print(f"\nHTTP Status Code: {response.status_code}")
    print(f"Response Headers: {response.headers.get('Content-Type')}")
    
    try:
        data = response.json()
        print("\nAPI Response:")
        print(json.dumps(data, indent=2))
        
        if data.get('status') == 'OK':
            print("\n✅ SUCCESS: Greeks Data Received")
            print(f"Total Strikes: {data['summary']['total_strikes']}")
        else:
            print("\n❌ API returned ERROR status")
            print(f"Error: {data.get('error')}")
            
    except json.JSONDecodeError:
        print(f"\n❌ Failed to decode JSON. Raw Text:\n{response.text}")
        
except Exception as e:
    print(f"\n❌ Greek Request Failed: {e}")

print("\n" + "=" * 70)
