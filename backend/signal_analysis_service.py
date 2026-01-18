"""
Signal Analysis Service
=======================

Provides detailed transparency into the strategy's decision making.
Wraps the core StrategyEngine to explain WHY a signal was generated or why it is holding.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict

logger = logging.getLogger(__name__)

class SignalAnalysisService:
    def __init__(self, historical_service, strategy_engine, ws_price_service, pcr_service, vix_service):
        self.historical_service = historical_service
        self.strategy = strategy_engine
        self.ws_price_service = ws_price_service
        self.pcr_service = pcr_service
        self.vix_service = vix_service
    
    def get_signal_analysis(self, symbol: str, fut_token: str) -> Dict:
        """
        Get complete signal analysis showing all conditions.
        """
        try:
            # 1. Get Live Price
            current_price = self.ws_price_service.get_price(fut_token, max_age_seconds=60) or 0
            
            # 2. Fetch History
            end_date = datetime.now()
            start_date = end_date - timedelta(days=2)
            
            df_5m = self.historical_service.get_candles(fut_token, "NFO", "FIVE_MINUTE", start_date, end_date, use_cache=False)
            df_15m = self.historical_service.get_candles(fut_token, "NFO", "FIFTEEN_MINUTE", start_date - timedelta(days=3), end_date, use_cache=False)
            
            # 3. External Data (PCR/VIX)
            pcr_data = self.pcr_service.get_pcr(symbol)
            vix_data = self.vix_service.get_vix() if self.vix_service else {'status': 'UNAVAILABLE'}
            
            # 4. Strategy Analysis
            # We use the EXACT same method as LiveEngine
            action, confidence, score, reasons = self.strategy.check_entry_signal(df_5m, df_15m)
            
            # 5. Format Output
            # Construct a human-readable breakdown from the 'reasons' dict returned by strategy
            
            conditions = {}
            
            # Trend
            conditions['trend'] = {
                'status': 'PASS' if 'Aligned' in str(reasons.get('trend', '')) else 'FAIL',
                'details': reasons.get('trend', 'Unknown')
            }
            
            # RSI
            conditions['rsi'] = {
                'status': 'PASS' if score > 0 else 'NEUTRAL', # Simplification
                'details': reasons.get('rsi', 'Unknown')
            }
            
            # Volume
            conditions['volume'] = {
                'status': 'PASS' if 'High' in str(reasons.get('volume', '')) else 'NEUTRAL',
                'details': reasons.get('volume', 'Unknown')
            }
            
            # Regime
            conditions['market_regime'] = {
                'status': 'WARNING' if 'Vol' in str(reasons.get('regime', '')) or 'Chop' in str(reasons.get('regime', '')) else 'PASS',
                'details': reasons.get('regime', 'Unknown')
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

            return {
                'status': 'OK',
                'symbol': symbol,
                'current_price': current_price,
                'verdict': {
                    'action': action,
                    'confidence': confidence,
                    'score': score,
                    'primary_reason': f"Score {score}/100 based on Trend, RSI, and Volume."
                },
                'conditions': conditions,
                'raw_reasons': reasons,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Signal analysis error for {symbol}: {e}", exc_info=True)
            return {'status': 'ERROR', 'error': str(e)}

