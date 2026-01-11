"""
Quick test script to check /reports endpoint
"""
import requests
import json

try:
    print("Testing /reports endpoint...")
    response = requests.get('http://localhost:5000/reports')
    
    print(f"Status Code: {response.status_code}")
    print(f"Response Headers: {dict(response.headers)}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"\n✅ Success! Reports count: {len(data.get('reports', []))}")
        print(json.dumps(data, indent=2))
    else:
        print(f"\n❌ Error {response.status_code}")
        print(f"Response: {response.text}")
        
except Exception as e:
    print(f"❌ Exception: {e}")
