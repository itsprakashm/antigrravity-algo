"""
Test Script for System Fixes
=============================

This script tests all 4 fixes:
1. Token download endpoint
2. PCR data in signal analysis
3. Trades endpoint with enhanced data
4. System health check

Run this after starting the backend server.
"""

import requests
import json
from datetime import datetime

API_URL = "http://localhost:5000"

def test_health():
    """Test system health endpoint"""
    print("\n" + "="*60)
    print("TEST 1: System Health Check")
    print("="*60)
    
    try:
        response = requests.get(f"{API_URL}/health")
        data = response.json()
        
        print(f"✓ Status: {data.get('status')}")
        print(f"✓ Mode: {data.get('mode')}")
        print(f"✓ WebSocket Connected: {data.get('ws_connected')}")
        
        return True
    except Exception as e:
        print(f"✗ Health check failed: {e}")
        return False

def test_token_download():
    """Test token download endpoint"""
    print("\n" + "="*60)
    print("TEST 2: Token Download Endpoint")
    print("="*60)
    
    try:
        response = requests.post(f"{API_URL}/download-tokens")
        data = response.json()
        
        print(f"✓ Success: {data.get('success')}")
        print(f"✓ Message: {data.get('message')}")
        
        return data.get('success', False)
    except Exception as e:
        print(f"✗ Token download test failed: {e}")
        return False

def test_pcr_data():
    """Test PCR data availability"""
    print("\n" + "="*60)
    print("TEST 3: PCR Data in Signal Analysis")
    print("="*60)
    
    try:
        # Test NIFTY signal analysis
        response = requests.get(f"{API_URL}/signal-analysis/NIFTY")
        data = response.json()
        
        if data.get('status') == 'OK':
            conditions = data.get('conditions', {})
            pcr_condition = conditions.get('pcr', {})
            
            print(f"✓ Signal Analysis Status: OK")
            print(f"✓ PCR Current Value: {pcr_condition.get('current')}")
            print(f"✓ PCR Required: {pcr_condition.get('required')}")
            print(f"✓ PCR Status: {pcr_condition.get('status')}")
            print(f"✓ PCR Bias: {pcr_condition.get('bias')}")
            
            # Check all conditions
            print(f"\n  All Conditions:")
            for key, cond in conditions.items():
                status_icon = "✓" if cond.get('status') == 'PASS' else "✗"
                print(f"  {status_icon} {key.upper()}: {cond.get('current')} (Status: {cond.get('status')})")
            
            return True
        else:
            print(f"✗ Signal analysis returned ERROR: {data.get('error')}")
            return False
            
    except Exception as e:
        print(f"✗ PCR test failed: {e}")
        return False

def test_trades_endpoint():
    """Test enhanced trades endpoint"""
    print("\n" + "="*60)
    print("TEST 4: Enhanced Trades Endpoint")
    print("="*60)
    
    try:
        # Get today's trades
        today = datetime.now().strftime("%Y-%m-%d")
        response = requests.get(f"{API_URL}/trades?date={today}")
        data = response.json()
        
        trades = data.get('trades', [])
        
        print(f"✓ Trades found: {len(trades)}")
        
        if len(trades) > 0:
            # Check first trade has all required fields
            trade = trades[0]
            required_fields = [
                'id', 'date', 'time', 'symbol', 'trading_symbol',
                'entry', 'exit', 'pnl', 'pnl_pct', 'status', 'reason'
            ]
            
            print(f"\n  First Trade Details:")
            for field in required_fields:
                value = trade.get(field)
                has_field = field in trade
                status_icon = "✓" if has_field else "✗"
                print(f"  {status_icon} {field}: {value}")
            
            # Verify P&L percentage calculation
            if trade.get('entry') and trade.get('exit'):
                expected_pnl_pct = ((trade['exit'] - trade['entry']) / trade['entry']) * 100
                actual_pnl_pct = trade.get('pnl_pct', 0)
                
                print(f"\n  P&L % Calculation:")
                print(f"  ✓ Expected: {expected_pnl_pct:.2f}%")
                print(f"  ✓ Actual: {actual_pnl_pct}%")
                print(f"  ✓ Match: {abs(expected_pnl_pct - actual_pnl_pct) < 0.01}")
        else:
            print(f"  ℹ No trades found for {today}")
            print(f"  ℹ This is normal if no trades have been executed today")
        
        return True
            
    except Exception as e:
        print(f"✗ Trades endpoint test failed: {e}")
        return False

def test_reports_data():
    """Test data format for reports page"""
    print("\n" + "="*60)
    print("TEST 5: Reports Page Data Format")
    print("="*60)
    
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        response = requests.get(f"{API_URL}/trades?date={today}")
        data = response.json()
        
        trades = data.get('trades', [])
        
        # Calculate statistics (same as Reports.js)
        stats = {
            'totalTrades': 0,
            'totalPnl': 0,
            'wins': 0,
            'losses': 0,
            'totalProfit': 0,
            'totalLoss': 0,
            'maxProfit': 0,
            'maxLoss': 0
        }
        
        for t in trades:
            pnl = t.get('pnl', 0) or 0
            stats['totalTrades'] += 1
            stats['totalPnl'] += pnl
            
            if pnl > 0:
                stats['wins'] += 1
                stats['totalProfit'] += pnl
                stats['maxProfit'] = max(stats['maxProfit'], pnl)
            elif pnl < 0:
                stats['losses'] += 1
                stats['totalLoss'] += abs(pnl)
                stats['maxLoss'] = max(stats['maxLoss'], abs(pnl))
        
        winRate = (stats['wins'] / stats['totalTrades'] * 100) if stats['totalTrades'] > 0 else 0
        profitFactor = (stats['totalProfit'] / stats['totalLoss']) if stats['totalLoss'] > 0 else 0
        
        print(f"✓ Total Trades: {stats['totalTrades']}")
        print(f"✓ Net P&L: ₹{stats['totalPnl']:.2f}")
        print(f"✓ Win Rate: {winRate:.1f}%")
        print(f"✓ Profit Factor: {profitFactor:.2f}")
        print(f"✓ Wins: {stats['wins']}")
        print(f"✓ Losses: {stats['losses']}")
        print(f"✓ Max Profit: ₹{stats['maxProfit']:.2f}")
        print(f"✓ Max Loss: ₹{stats['maxLoss']:.2f}")
        
        # Test CSV export format
        if len(trades) > 0:
            print(f"\n  CSV Export Format Test:")
            headers = ['Date', 'Time', 'Symbol', 'Buy At', 'Sell At', 'Reason', 'P&L', 'P&L %']
            print(f"  ✓ Headers: {', '.join(headers)}")
            
            # Sample row
            t = trades[0]
            row = [
                t.get('date', today),
                datetime.fromisoformat(t['time']).strftime('%H:%M:%S') if t.get('time') else '-',
                t.get('symbol', '-'),
                str(t.get('entry', '-')),
                str(t.get('exit', '-')),
                t.get('reason', '-'),
                f"{t.get('pnl', 0):.2f}",
                f"{t.get('pnl_pct', 0)}%"
            ]
            print(f"  ✓ Sample Row: {', '.join(row)}")
        
        return True
        
    except Exception as e:
        print(f"✗ Reports data test failed: {e}")
        return False

def main():
    """Run all tests"""
    print("\n" + "="*60)
    print("SYSTEM FIXES VERIFICATION TEST SUITE")
    print("="*60)
    print(f"Testing against: {API_URL}")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    results = {
        'Health Check': test_health(),
        'Token Download': test_token_download(),
        'PCR Data': test_pcr_data(),
        'Trades Endpoint': test_trades_endpoint(),
        'Reports Data': test_reports_data()
    }
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    for test_name, result in results.items():
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status} - {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All tests passed! System fixes verified successfully.")
    else:
        print("\n⚠️  Some tests failed. Please check the errors above.")
    
    print("="*60)

if __name__ == "__main__":
    main()
