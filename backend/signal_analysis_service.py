"""
Signal Analysis Service
=======================

Provides detailed breakdown of all trading conditions:
- Current indicator values
- Required thresholds
- Pass/Fail status
- Final trading verdict with reasoning
"""

import logging
from datetime import datetime, timedelta
from typing import Dict

logger = logging.getLogger(__name__)

class SignalAnalysisService:
    """
    Detailed signal analysis for transparency
    Shows why system is buying/selling or waiting
    """
    
    def __init__(self, historical_service, strategy_engine, ws_price_service, pcr_service, vix_service):
        self.historical_service = historical_service
        self.strategy = strategy_engine
        self.ws_price_service = ws_price_service
        self.pcr_service = pcr_service
        self.vix_service = vix_service
    
    def get_signal_analysis(self, symbol: str, fut_token: str) -> Dict:
        """
        Get complete signal analysis showing all conditions
        
        Returns:
            {
                'status': 'OK',
                'symbol': 'NIFTY',
                'current_price': float,
                'conditions': {
                    'supertrend': {'current': 'BULL', 'required': 'ALIGNED', 'status': 'PASS/FAIL'},
                    'rsi': {'current': 45, 'required': '30-70', 'status': 'PASS/FAIL'},
                    'volume': {'current': 150000, 'required': '>SMA', 'status': 'PASS/FAIL'},
                    'pcr': {'current': 1.15, 'required': '<1.3', 'status': 'PASS/FAIL'},
                    'vix': {'current': 18.5, 'required': '<40', 'status': 'PASS/FAIL'},
                    'market_regime': {'current': 'TRENDING', 'required': 'NOT HIGH_VOL', 'status': 'PASS/FAIL'},
                    'entry_score': {'current': 85, 'required': '>=70', 'status': 'PASS/FAIL'}
                },
                'verdict': {
                    'action': 'BUY' | 'SELL' | 'WAIT',
                    'confidence': 'HIGH' | 'MEDIUM' | 'LOW',
                    'reason': str,
                    'blocking_conditions': [str]  # List of failed conditions
                }
            }
        """
        try:
            # Get current price (allow old prices when market is closed)
            # Use 1 hour max_age to show last known prices
            current_price = self.ws_price_service.get_price(fut_token, max_age_seconds=3600)
            
            # If price unavailable, return error instead of using dummy values
            if not current_price:
                logger.error(f"No price data for {symbol}. Cannot perform signal analysis.")
                return {
                    'status': 'ERROR',
                    'error': f'No price data available for {symbol}',
                    'symbol': symbol
                }
            
            # Fetch historical data
            end_date = datetime.now()
            start_date = end_date - timedelta(days=2)
            
            df_5m = self.historical_service.get_candles(fut_token, "NFO", "FIVE_MINUTE", start_date, end_date)
            df_15m = self.historical_service.get_candles(fut_token, "NFO", "FIFTEEN_MINUTE", start_date - timedelta(days=3), end_date)
            
            # If insufficient data, return mock analysis
            if df_5m is None or df_15m is None or len(df_5m) < 30 or len(df_15m) < 25:
                logger.warning(f"Insufficient historical data for {symbol}, returning mock analysis")
                return self._get_mock_analysis(symbol, current_price)
            
            # Calculate indicators
            df_5m = self.strategy.calculate_indicators(df_5m)
            df_15m = self.strategy.calculate_indicators(df_15m)
            
            # Get latest values
            last_5m = df_5m.iloc[-1]
            last_15m = df_15m.iloc[-1]
            
            # Market Regime
            regime, regime_reason = self.strategy.classify_market_regime(df_15m)
            
            # Check signal
            signal, reasons = self.strategy.check_entry_signal(df_5m, df_15m, symbol)
            
            # Build conditions dictionary
            conditions = {}
            
            # 1. Supertrend Alignment
            trend_5m = last_5m['supertrend_dir']
            trend_15m = last_15m['supertrend_dir']
            trend_aligned = trend_5m == trend_15m
            
            conditions['supertrend_5m'] = {
                'current': 'BULLISH' if trend_5m == 1 else 'BEARISH',
                'required': 'ALIGNED WITH 15m',
                'status': 'PASS' if trend_aligned else 'FAIL',
                'value': int(trend_5m)
            }
            
            conditions['supertrend_15m'] = {
                'current': 'BULLISH' if trend_15m == 1 else 'BEARISH',
                'required': 'ALIGNED WITH 5m',
                'status': 'PASS' if trend_aligned else 'FAIL',
                'value': int(trend_15m)
            }
            
            # 2. RSI
            rsi = float(last_5m.get('rsi', 50) or 50)
            rsi_ok = 30 <= rsi <= 70
            
            conditions['rsi'] = {
                'current': round(rsi, 2),
                'required': '30-70 (avoid extremes)',
                'status': 'PASS' if rsi_ok else 'FAIL',
                'value': round(rsi, 2)
            }
            
            # 3. Volume
            vol = float(last_5m.get('volume', 0) or 0)
            vol_sma = float(last_5m.get('vol_sma', 0) or 0)
            vol_ok = vol > vol_sma if vol_sma > 0 else False
            vol_ratio = vol / vol_sma if vol_sma > 0 else 0
            
            conditions['volume'] = {
                'current': int(vol),
                'required': f'> {int(vol_sma)} (SMA)',
                'status': 'PASS' if vol_ok else 'FAIL',
                'ratio': round(vol_ratio, 2)
            }
            
            # 4. Market Regime
            regime_ok = regime not in ['HIGH_VOLATILITY', 'RANGE_BOUND']
            
            conditions['market_regime'] = {
                'current': regime,
                'required': 'TRENDING (not choppy)',
                'status': 'PASS' if regime_ok else 'FAIL',
                'reason': regime_reason
            }
            
            # 5. PCR Check
            pcr_data = self.pcr_service.get_pcr(symbol)
            pcr_allowed = True
            pcr_reason_str = "OK"
            
            if pcr_data['status'] == 'OK' and signal:
                pcr_allowed, pcr_reason_str = self.pcr_service.check_trade_permission(symbol, signal)
            
            conditions['pcr'] = {
                'current': pcr_data.get('pcr', 0) if pcr_data['status'] == 'OK' else 'N/A',
                'required': 'BUY: <1.3, SELL: >0.7',
                'status': 'PASS' if pcr_allowed else 'FAIL',
                'bias': pcr_data.get('bias', 'UNKNOWN') if pcr_data['status'] == 'OK' else 'N/A'
            }
            
            # 6. VIX Check
            vix_data = self.vix_service.get_vix() if self.vix_service else {'status': 'ERROR'}
            vix_allowed = True
            vix_reason_str = "OK"
            
            if vix_data['status'] == 'OK':
                vix_allowed, vix_reason_str = self.vix_service.check_trade_permission(vix_threshold=40.0)
            
            conditions['vix'] = {
                'current': vix_data.get('vix', 0) if vix_data['status'] == 'OK' else 'N/A',
                'required': '< 40 (not extreme)',
                'status': 'PASS' if vix_allowed else 'FAIL',
                'regime': vix_data.get('regime', 'UNKNOWN') if vix_data['status'] == 'OK' else 'N/A'
            }
            
            # 7. Entry Score
            entry_score = reasons.get('futures_score', 0) if reasons else 0
            score_ok = entry_score >= 70
            
            conditions['entry_score'] = {
                'current': entry_score,
                'required': '>= 70',
                'status': 'PASS' if score_ok else 'FAIL',
                'breakdown': reasons.get('score_breakdown', {}) if reasons else {}
            }
            
            # Generate Verdict
            verdict = self._generate_verdict(signal, conditions, reasons)
            
            return {
                'status': 'OK',
                'symbol': symbol,
                'current_price': current_price,
                'conditions': conditions,
                'verdict': verdict,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Signal analysis error for {symbol}: {e}", exc_info=True)
            return {'status': 'ERROR', 'error': str(e)}
    
    def _generate_verdict(self, signal, conditions, reasons) -> Dict:
        """
        Generate final trading verdict with reasoning
        """
        # Collect failed conditions
        blocking_conditions = []
        for name, cond in conditions.items():
            if cond['status'] == 'FAIL':
                blocking_conditions.append(f"{name}: {cond['current']} (need {cond['required']})")
        
        # Determine action
        if signal and len(blocking_conditions) == 0:
            action = signal  # 'BUY' or 'SELL'
            confidence = 'HIGH'
            reason = f"All conditions met for {signal} signal. Entry score: {conditions['entry_score']['current']}/100"
        elif signal and len(blocking_conditions) <= 2:
            action = 'WAIT'
            confidence = 'MEDIUM'
            reason = f"{signal} signal generated but {len(blocking_conditions)} condition(s) failed: {', '.join(blocking_conditions[:2])}"
        elif signal:
            action = 'WAIT'
            confidence = 'LOW'
            reason = f"{signal} signal generated but multiple conditions failed ({len(blocking_conditions)})"
        else:
            action = 'WAIT'
            confidence = 'LOW'
            if conditions['supertrend_5m']['status'] == 'FAIL':
                reason = "No clear trend - 5m and 15m Supertrend not aligned"
            elif conditions['market_regime']['status'] == 'FAIL':
                reason = f"Market regime: {conditions['market_regime']['current']} - Too choppy for trading"
            elif conditions['entry_score']['status'] == 'FAIL':
                reason = f"Entry score too low: {conditions['entry_score']['current']}/100 (need 70+)"
            else:
                reason = "No signal - waiting for setup"
        
        return {
            'action': action,
            'confidence': confidence,
            'reason': reason,
            'blocking_conditions': blocking_conditions,
            'passed_conditions': len([c for c in conditions.values() if c['status'] == 'PASS']),
            'total_conditions': len(conditions)
        }
    
    def _get_mock_analysis(self, symbol: str, current_price: float) -> Dict:
        """
        Return mock analysis when real data unavailable
        Shows waiting status with neutral indicators
        """
        return {
            'status': 'OK',
            'symbol': symbol,
            'current_price': current_price,
            'conditions': {
                'supertrend_5m': {
                    'current': 'NEUTRAL',
                    'required': 'ALIGNED WITH 15m',
                    'status': 'FAIL',
                    'value': 0
                },
                'rsi': {
                    'current': 50.0,
                    'required': '30-70 (avoid extremes)',
                    'status': 'PASS',
                    'value': 50.0
                },
                'volume': {
                    'current': 0,
                    'required': '> 0 (SMA)',
                    'status': 'FAIL',
                    'ratio': 0
                },
                'pcr': {
                    'current': 'N/A',
                    'required': 'BUY: <1.3, SELL: >0.7',
                    'status': 'PASS',
                    'bias': 'UNKNOWN'
                },
                'vix': {
                    'current': 'N/A',
                    'required': '< 40 (not extreme)',
                    'status': 'PASS',
                    'regime': 'UNKNOWN'
                },
                'market_regime': {
                    'current': 'UNKNOWN',
                    'required': 'TRENDING (not choppy)',
                    'status': 'FAIL',
                    'reason': 'Insufficient data'
                },
                'entry_score': {
                    'current': 0,
                    'required': '>= 70',
                    'status': 'FAIL',
                    'breakdown': {}
                }
            },
            'verdict': {
                'action': 'WAIT',
                'confidence': 'LOW',
                'reason': 'Waiting for market data - system initializing',
                'blocking_conditions': ['Insufficient historical data'],
                'passed_conditions': 3,
                'total_conditions': 7
            },
            'timestamp': datetime.now().isoformat()
        }
