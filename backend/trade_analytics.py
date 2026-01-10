"""
Trade Analytics Module
Advanced analytics and visualizations for trade performance
"""

import logging
from datetime import datetime, timedelta
from models import TradeInfo
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

class TradeAnalytics:
    def __init__(self):
        pass
    
    def get_equity_curve(self, start_date=None, end_date=None):
        """
        Generate equity curve data
        
        Returns:
            list: [{date, equity, pnl}]
        """
        try:
            if end_date is None:
                end_date = datetime.now().date()
            if start_date is None:
                start_date = end_date - timedelta(days=30)
            
            trades = TradeInfo.query.filter(
                TradeInfo.date >= start_date,
                TradeInfo.date <= end_date,
                TradeInfo.status == 'CLOSED'
            ).order_by(TradeInfo.timestamp).all()
            
            if not trades:
                return []
            
            equity_curve = []
            running_pnl = 0
            
            for trade in trades:
                running_pnl += (trade.pnl or 0)
                equity_curve.append({
                    'timestamp': trade.timestamp.isoformat() if trade.timestamp else None,
                    'date': trade.date.isoformat(),
                    'equity': round(running_pnl, 2),
                    'pnl': round(trade.pnl or 0, 2),
                    'symbol': trade.symbol,
                    'trading_symbol': trade.trading_symbol
                })
            
            return equity_curve
            
        except Exception as e:
            logger.error(f"Equity curve generation error: {e}")
            return []
    
    def get_pnl_distribution(self, start_date=None, end_date=None):
        """
        Get P&L distribution for histogram
        
        Returns:
            dict: {bins, counts, stats}
        """
        try:
            if end_date is None:
                end_date = datetime.now().date()
            if start_date is None:
                start_date = end_date - timedelta(days=30)
            
            trades = TradeInfo.query.filter(
                TradeInfo.date >= start_date,
                TradeInfo.date <= end_date,
                TradeInfo.status == 'CLOSED'
            ).all()
            
            if not trades:
                return {'bins': [], 'counts': [], 'stats': {}}
            
            pnls = [t.pnl or 0 for t in trades]
            
            # Create histogram bins
            hist, bin_edges = np.histogram(pnls, bins=20)
            
            # Calculate statistics
            stats = {
                'mean': round(np.mean(pnls), 2),
                'median': round(np.median(pnls), 2),
                'std': round(np.std(pnls), 2),
                'min': round(min(pnls), 2),
                'max': round(max(pnls), 2),
                'positive_count': len([p for p in pnls if p > 0]),
                'negative_count': len([p for p in pnls if p < 0])
            }
            
            return {
                'bins': [round(float(b), 2) for b in bin_edges],
                'counts': [int(c) for c in hist],
                'stats': stats
            }
            
        except Exception as e:
            logger.error(f"P&L distribution error: {e}")
            return {'bins': [], 'counts': [], 'stats': {}}
    
    def get_performance_by_time_of_day(self, start_date=None, end_date=None):
        """
        Analyze performance by hour of day
        
        Returns:
            list: [{hour, trades, avg_pnl, win_rate}]
        """
        try:
            if end_date is None:
                end_date = datetime.now().date()
            if start_date is None:
                start_date = end_date - timedelta(days=30)
            
            trades = TradeInfo.query.filter(
                TradeInfo.date >= start_date,
                TradeInfo.date <= end_date,
                TradeInfo.status == 'CLOSED'
            ).all()
            
            if not trades:
                return []
            
            # Group by hour
            hourly_data = {}
            for hour in range(9, 16):  # 9 AM to 3 PM
                hourly_data[hour] = {'trades': [], 'pnls': []}
            
            for trade in trades:
                if trade.timestamp:
                    hour = trade.timestamp.hour
                    if hour in hourly_data:
                        hourly_data[hour]['trades'].append(trade)
                        hourly_data[hour]['pnls'].append(trade.pnl or 0)
            
            # Calculate metrics
            result = []
            for hour in sorted(hourly_data.keys()):
                data = hourly_data[hour]
                if data['trades']:
                    wins = len([p for p in data['pnls'] if p > 0])
                    total = len(data['trades'])
                    
                    result.append({
                        'hour': hour,
                        'hour_label': f"{hour:02d}:00",
                        'trades': total,
                        'avg_pnl': round(sum(data['pnls']) / total, 2) if total > 0 else 0,
                        'win_rate': round(wins / total * 100, 2) if total > 0 else 0,
                        'total_pnl': round(sum(data['pnls']), 2)
                    })
            
            return result
            
        except Exception as e:
            logger.error(f"Time of day analysis error: {e}")
            return []
    
    def get_performance_by_symbol(self, start_date=None, end_date=None):
        """
        Compare performance between NIFTY and BANKNIFTY
        
        Returns:
            dict: {NIFTY: {...}, BANKNIFTY: {...}}
        """
        try:
            if end_date is None:
                end_date = datetime.now().date()
            if start_date is None:
                start_date = end_date - timedelta(days=30)
            
            trades = TradeInfo.query.filter(
                TradeInfo.date >= start_date,
                TradeInfo.date <= end_date,
                TradeInfo.status == 'CLOSED'
            ).all()
            
            if not trades:
                return {}
            
            # Group by symbol
            symbol_data = {'NIFTY': [], 'BANKNIFTY': []}
            
            for trade in trades:
                if trade.symbol in symbol_data:
                    symbol_data[trade.symbol].append(trade)
            
            # Calculate metrics for each symbol
            result = {}
            for symbol, symbol_trades in symbol_data.items():
                if symbol_trades:
                    total = len(symbol_trades)
                    wins = len([t for t in symbol_trades if (t.pnl or 0) > 0])
                    total_pnl = sum([t.pnl or 0 for t in symbol_trades])
                    
                    result[symbol] = {
                        'trades': total,
                        'wins': wins,
                        'losses': total - wins,
                        'win_rate': round(wins / total * 100, 2) if total > 0 else 0,
                        'total_pnl': round(total_pnl, 2),
                        'avg_pnl': round(total_pnl / total, 2) if total > 0 else 0
                    }
            
            return result
            
        except Exception as e:
            logger.error(f"Symbol performance analysis error: {e}")
            return {}
    
    def get_performance_by_day_of_week(self, start_date=None, end_date=None):
        """
        Analyze performance by day of week
        
        Returns:
            list: [{day, day_name, trades, avg_pnl, win_rate}]
        """
        try:
            if end_date is None:
                end_date = datetime.now().date()
            if start_date is None:
                start_date = end_date - timedelta(days=30)
            
            trades = TradeInfo.query.filter(
                TradeInfo.date >= start_date,
                TradeInfo.date <= end_date,
                TradeInfo.status == 'CLOSED'
            ).all()
            
            if not trades:
                return []
            
            # Group by day of week
            day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
            daily_data = {i: {'trades': [], 'pnls': []} for i in range(5)}
            
            for trade in trades:
                day_of_week = trade.date.weekday()
                if day_of_week < 5:  # Monday to Friday
                    daily_data[day_of_week]['trades'].append(trade)
                    daily_data[day_of_week]['pnls'].append(trade.pnl or 0)
            
            # Calculate metrics
            result = []
            for day in range(5):
                data = daily_data[day]
                if data['trades']:
                    wins = len([p for p in data['pnls'] if p > 0])
                    total = len(data['trades'])
                    
                    result.append({
                        'day': day,
                        'day_name': day_names[day],
                        'trades': total,
                        'avg_pnl': round(sum(data['pnls']) / total, 2) if total > 0 else 0,
                        'win_rate': round(wins / total * 100, 2) if total > 0 else 0,
                        'total_pnl': round(sum(data['pnls']), 2)
                    })
            
            return result
            
        except Exception as e:
            logger.error(f"Day of week analysis error: {e}")
            return []
    
    def get_exit_reason_breakdown(self, start_date=None, end_date=None):
        """
        Analyze trades by exit reason
        
        Returns:
            dict: {reason: {count, avg_pnl, win_rate}}
        """
        try:
            if end_date is None:
                end_date = datetime.now().date()
            if start_date is None:
                start_date = end_date - timedelta(days=30)
            
            trades = TradeInfo.query.filter(
                TradeInfo.date >= start_date,
                TradeInfo.date <= end_date,
                TradeInfo.status == 'CLOSED'
            ).all()
            
            if not trades:
                return {}
            
            # Group by exit reason
            reason_data = {}
            
            for trade in trades:
                reason = trade.exit_reason or 'UNKNOWN'
                if reason not in reason_data:
                    reason_data[reason] = {'trades': [], 'pnls': []}
                
                reason_data[reason]['trades'].append(trade)
                reason_data[reason]['pnls'].append(trade.pnl or 0)
            
            # Calculate metrics
            result = {}
            for reason, data in reason_data.items():
                if data['trades']:
                    wins = len([p for p in data['pnls'] if p > 0])
                    total = len(data['trades'])
                    
                    result[reason] = {
                        'count': total,
                        'avg_pnl': round(sum(data['pnls']) / total, 2) if total > 0 else 0,
                        'win_rate': round(wins / total * 100, 2) if total > 0 else 0,
                        'total_pnl': round(sum(data['pnls']), 2)
                    }
            
            return result
            
        except Exception as e:
            logger.error(f"Exit reason analysis error: {e}")
            return {}
    
    def get_trade_duration_analysis(self, start_date=None, end_date=None):
        """
        Analyze trade duration vs P&L
        
        Returns:
            list: [{duration_minutes, pnl, symbol}]
        """
        try:
            if end_date is None:
                end_date = datetime.now().date()
            if start_date is None:
                start_date = end_date - timedelta(days=30)
            
            trades = TradeInfo.query.filter(
                TradeInfo.date >= start_date,
                TradeInfo.date <= end_date,
                TradeInfo.status == 'CLOSED'
            ).all()
            
            if not trades:
                return []
            
            result = []
            for trade in trades:
                # Calculate duration if we have exit time
                # Note: exit_time field doesn't exist in current model
                # This is a placeholder for future enhancement
                duration = 0  # Would calculate from entry to exit timestamp
                
                result.append({
                    'duration_minutes': duration,
                    'pnl': round(trade.pnl or 0, 2),
                    'symbol': trade.symbol,
                    'trading_symbol': trade.trading_symbol
                })
            
            return result
            
        except Exception as e:
            logger.error(f"Duration analysis error: {e}")
            return []
