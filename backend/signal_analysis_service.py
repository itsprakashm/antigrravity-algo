"""
Signal Analysis Service
=======================

Provides detailed transparency into the strategy's decision making.
Wraps the core StrategyEngine to explain WHY a signal was generated or why it is holding.
"""

import logging
from datetime import datetime, timedelta
import time
from typing import Dict

logger = logging.getLogger(__name__)

class SignalAnalysisService:
    def __init__(self, historical_service, strategy_engine, ws_price_service, pcr_service, vix_service, instrument_config=None, candle_service=None):
        self.historical_service = historical_service
        self.strategy = strategy_engine
        self.ws_price_service = ws_price_service
        self.pcr_service = pcr_service
        self.vix_service = vix_service
        self.instrument_config = instrument_config or {}
        self.candle_service = candle_service
    
    def get_signal_analysis(self, symbol: str, fut_token: str) -> Dict:
        """
        Get complete signal analysis showing all conditions.
        Returns numeric confidence (0-100) matching strategy engine.
        Using Hybrid Candle Service for zero-lag data.
        """
        try:
            # 1. Get Live Price
            current_price = self.ws_price_service.get_price(fut_token, max_age_seconds=60) or 0
            
            # 2. Fetch Hybrid Data (History + Live Ticks)
            df_5m = None
            df_15m = None
            
            if self.candle_service:
                df_5m = self.candle_service.get_candles(symbol, "FIVE_MINUTE")
                df_15m = self.candle_service.get_candles(symbol, "FIFTEEN_MINUTE")
            
            # Fallback for initialization or if CandleService not ready
            if (df_5m is None or df_5m.empty) or (df_15m is None or df_15m.empty):
                # Try simple historical fetch if Hybrid is empty (Should generally be handled by CandleService init)
                logger.warning(f"⚠️ Candle Service data empty for {symbol}. Attempting direct fetch.")
                end_date = datetime.now()
                start_date = end_date - timedelta(days=5)
                
                if df_5m is None or df_5m.empty:
                    df_5m = self.historical_service.get_candles(fut_token, "NFO", "FIVE_MINUTE", start_date, end_date)
                    
                if df_15m is None or df_15m.empty:
                    df_15m = self.historical_service.get_candles(fut_token, "NFO", "FIFTEEN_MINUTE", start_date, end_date)
            
            # 3. External Data (PCR/VIX)
            pcr_data = self.pcr_service.get_pcr(symbol)
            vix_data = self.vix_service.get_vix() if self.vix_service else {'status': 'UNAVAILABLE'}
            
            # 4. Strategy Analysis (Now returns numeric confidence)
            action, confidence, score, reasons = self.strategy.check_entry_signal(df_5m, df_15m)
            
            # DEBUG: Log what we received
            logger.info(f"Signal Analysis for {symbol}:")
            logger.info(f"  Action: {action}, Confidence: {confidence}, Score: {score}")
            logger.info(f"  Reasons keys: {list(reasons.keys())}")
            logger.info(f"  Reasons: {reasons}")
            
            # Check if we have data issues
            if df_5m is None or len(df_5m) < 20:
                logger.warning(f"Insufficient 5m data for {symbol}: {len(df_5m) if df_5m is not None else 0} candles")
            if df_15m is None or len(df_15m) < 20:
                logger.warning(f"Insufficient 15m data for {symbol}: {len(df_15m) if df_15m is not None else 0} candles")
            
            # 5. Format Output with better defaults
            conditions = {}
            
            # Trend
            trend_detail = reasons.get('trend', 'No trend data available')
            conditions['trend'] = {
                'status': 'PASS' if 'Aligned' in str(trend_detail) else 'FAIL',
                'details': trend_detail
            }
            
            # RSI
            rsi_detail = reasons.get('rsi', 'RSI calculation pending')
            conditions['rsi'] = {
                'status': 'PASS' if score > 0 else 'NEUTRAL',
                'details': rsi_detail
            }
            
            # Volume
            volume_detail = reasons.get('volume', 'Volume data pending')
            conditions['volume'] = {
                'status': 'PASS' if 'High' in str(volume_detail) else 'NEUTRAL',
                'details': volume_detail
            }
            
            # Regime
            regime_detail = reasons.get('regime', 'Regime analysis pending')
            conditions['market_regime'] = {
                'status': 'WARNING' if 'Vol' in str(regime_detail) or 'Chop' in str(regime_detail) else 'PASS',
                'details': regime_detail
            }

            # PCR
            conditions['pcr'] = {
                'value': pcr_data.get('pcr', 'N/A'),
                'bias': pcr_data.get('bias', 'N/A')
            }
            
            # VIX
            conditions['vix'] = {
                'value': vix_data.get('vix', 'N/A'),
                'regime': vix_data.get('regime', 'N/A')
            }
            
            # Map numeric confidence to label for backward compatibility
            if confidence >= 75:
                confidence_label = "HIGH"
            elif confidence >= 50:
                confidence_label = "MEDIUM"
            else:
                confidence_label = "LOW"

            return {
                'status': 'OK',
                'symbol': symbol,
                'current_price': current_price,
                'verdict': {
                    'action': action,
                    'confidence': confidence,  # Numeric 0-100
                    'confidence_label': confidence_label,  # For display
                    'score': score,
                    'primary_reason': f"Score {score}/100 based on Trend, RSI, and Volume.",
                    'passed_conditions': sum(1 for c in conditions.values() if isinstance(c, dict) and c.get('status') == 'PASS')
                },
                'conditions': conditions,
                'raw_reasons': reasons,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Signal analysis error for {symbol}: {e}", exc_info=True)
            return {'status': 'ERROR', 'error': str(e)}

