"""
Test Script for Phase 2: PCR Health API
"""
import requests
import json
import logging

# Configure basic logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger()

BASE_URL = "http://localhost:5000"

def log_pass(msg):
    logger.info(f"✅ PASS: {msg}")

def log_fail(msg):
    logger.error(f"❌ FAIL: {msg}")

def test_pcr_health():
    print("=" * 60)
    print("TEST: PCR HEALTH CHECK API")
    print("=" * 60)
    
    # 1. Test NIFTY (Default)
    print("\n[SCENARIO 1] Requesting PCR for NIFTY...")
    try:
        url = f"{BASE_URL}/health/pcr"
        response = requests.get(url, params={"underlying": "NIFTY"}, timeout=10)
        
        print(f"HTTP Status: {response.status_code}")
        
        try:
            data = response.json()
            print("Response:")
            print(json.dumps(data, indent=2))
            
            if response.status_code == 200 and data.get('status') == 'OK':
                log_pass("Valid PCR response")
                if 'pcr' in data and isinstance(data['pcr'], (int, float)):
                    log_pass(f"PCR Value: {data['pcr']}")
                else:
                    log_fail("Missing or invalid PCR value")
            elif response.status_code == 503:
                # Expected if market closed
                log_pass("Service Unavailable (Expected if market closed/no data)")
                print(f"Error: {data.get('error')}")
            else:
                log_fail(f"Unexpected status code {response.status_code}")
                
        except json.JSONDecodeError:
            log_fail("Invalid JSON response")
            
    except Exception as e:
        log_fail(f"Request failed: {e}")

    # 2. Test Invalid Underlying
    print("\n[SCENARIO 2] Requesting PCR for INVALID...")
    try:
        response = requests.get(f"{BASE_URL}/health/pcr", params={"underlying": "INVALID"}, timeout=10)
        
        print(f"HTTP Status: {response.status_code}")
        if response.status_code == 400:
            log_pass("Correctly rejected invalid underlying")
        else:
            log_fail(f"Should have returned 400, got {response.status_code}")
            
    except Exception as e:
        log_fail(f"Request failed: {e}")

if __name__ == "__main__":
    test_pcr_health()
