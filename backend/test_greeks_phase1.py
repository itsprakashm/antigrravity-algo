"""
Test Script for Option Greeks Phase 1
Tests the health check endpoint without affecting live trading
"""

import requests
import json
from datetime import datetime

BASE_URL = "http://localhost:5000"

def test_basic_health():
    """Test basic backend health"""
    print("=" * 60)
    print("TEST 1: Basic Health Check")
    print("=" * 60)
    
    try:
        response = requests.get(f"{BASE_URL}/health")
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_greeks_health(underlying="NIFTY", expiry=None):
    """Test Option Greeks health check"""
    print("\n" + "=" * 60)
    print(f"TEST 2: Option Greeks Health Check - {underlying}")
    print("=" * 60)
    
    try:
        params = {"underlying": underlying}
        if expiry:
            params["expiry"] = expiry
        
        print(f"Request: GET /health/option-greeks")
        print(f"Params: {params}")
        
        response = requests.get(f"{BASE_URL}/health/option-greeks", params=params)
        
        print(f"\nStatus Code: {response.status_code}")
        result = response.json()
        print(f"\nResponse:")
        print(json.dumps(result, indent=2))
        
        # Detailed analysis if successful
        if result.get('status') == 'OK':
            print("\n✅ VALIDATION PASSED!")
            summary = result.get('summary', {})
            print(f"\n📊 Summary:")
            print(f"  Total Strikes: {summary.get('total_strikes')}")
            print(f"  CE Count: {summary.get('ce_count')}")
            print(f"  PE Count: {summary.get('pe_count')}")
            print(f"  Delta Range: {summary.get('delta_range')}")
            print(f"  IV Range: {summary.get('iv_range')}")
            return True
        else:
            print("\n❌ VALIDATION FAILED!")
            print(f"  Error: {result.get('error')}")
            return False
            
    except Exception as e:
        print(f"\n❌ Exception: {e}")
        return False

def test_greeks_health_banknifty():
    """Test BANKNIFTY Greeks"""
    return test_greeks_health("BANKNIFTY")

def test_invalid_underlying():
    """Test error handling for invalid underlying"""
    print("\n" + "=" * 60)
    print("TEST 3: Invalid Underlying (Should Fail Gracefully)")
    print("=" * 60)
    
    try:
        params = {"underlying": "INVALID"}
        response = requests.get(f"{BASE_URL}/health/option-greeks", params=params)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
        
        # Should return 400 Bad Request
        return response.status_code == 400
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def run_all_tests():
    """Run all Phase 1 tests"""
    print("\n" + "🚀" * 30)
    print("OPTION GREEKS PHASE 1 - TEST SUITE")
    print("🚀" * 30)
    print(f"\nTimestamp: {datetime.now().isoformat()}")
    print(f"Target: {BASE_URL}")
    
    results = {}
    
    # Test 1: Basic Health
    results['basic_health'] = test_basic_health()
    
    # Test 2: Greeks Health - NIFTY
    results['greeks_nifty'] = test_greeks_health("NIFTY")
    
    # Test 3: Greeks Health - BANKNIFTY
    results['greeks_banknifty'] = test_greeks_health_banknifty()
    
    # Test 4: Invalid Input
    results['invalid_input'] = test_invalid_underlying()
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{test_name:.<50} {status}")
    
    total = len(results)
    passed = sum(results.values())
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED! Phase 1 is ready.")
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Check logs above.")

if __name__ == "__main__":
    try:
        run_all_tests()
    except KeyboardInterrupt:
        print("\n\n⚠️  Tests interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Test suite error: {e}")
