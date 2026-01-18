"""
Check if WebSocket service has MySQL
"""
import requests

response = requests.get('http://localhost:5000/ws-debug').json()
print(f"WebSocket Connected: {response.get('connected')}")
print(f"Prices Count: {response.get('prices_count')}")

# We need to add a debug endpoint to check mysql_db status
# For now, let's check the backend logs

print("\nTo verify MySQL in WebSocket, check backend console for:")
print("  '✅ WebSocket Service: MySQL database service connected'")
print("  OR")
print("  '⚠️ WebSocket Service: MySQL database service NOT available'")
print("\nAlso check for:")
print("  '✅ First MySQL price stored: ...'")
print("  OR")
print("  '⚠️ MySQL store failed for ...'")
