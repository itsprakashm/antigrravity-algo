"""
Performance Tracking Module
Tracks real-time and historical trading performance metrics
"""

import logging
from datetime import datetime, timedelta
from models import db, TradeInfo, DailyStats
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

class PerformanceTracker:
    def __init__(self):
        self.starting_balance = 100000  # Default starting balance
        
    def update_daily_stats(self, date=None):
        """
        Update DailyStats table with latest trade data
        
        Args:
            date: Date to update (defaults to today)
        """
        try:
            if date is None:
                date = datetime.now().date()
            
            # Get all trades for the date
            trades = TradeInfo.query.filter(
                TradeInfo.date == date
            ).all()
            
            if not trades:
                logger.info(f"No trades found for {date}")
                return
            
            # Calculate stats
            total_trades = len(trades)
            closed_trades = [t for t in trades if t.status == 'CLOSED']
            
            total_pnl = sum([t.pnl or 0 for t in closed_trades])
            
            # Calculate max drawdown for the day
            max_drawdown = self.calculate_intraday_drawdown(closed_trades)
            
            # Update or create DailyStats record
            daily_stat = DailyStats.query.filter_by(date=date).first()
            
            if daily_stat:
                daily_stat.total_trades = total_trades
                daily_stat.total_pnl = total_pnl
                daily_stat.max_drawdown = max_drawdown
            else:
                daily_stat = DailyStats(
                    date=date,
                    total_trades=total_trades,
                    total_pnl=total_pnl,
                    max_drawdown=max_drawdown
                )
                db.session.add(daily_stat)
            
            db.session.commit()
            logger.info(f"Updated daily stats for {date}: {total_trades} trades, P&L: ₹{total_pnl:.2f}")
            
        except Exception as e:
            logger.error(f"Error updating daily stats: {e}")
            db.session.rollback()
    
    def calculate_intraday_drawdown(self, trades):
        """
        Calculate maximum intraday drawdown
        
        Args:
            trades: List of closed trades
            
        Returns:
            float: Maximum drawdown amount
        """
        try:
            if not trades:
                return 0.0
            
            # Sort trades by timestamp
            sorted_trades = sorted(trades, key=lambda t: t.timestamp)
            
            # Calculate running P&L
            running_pnl = 0
            peak_pnl = 0
            max_drawdown = 0
            
            for trade in sorted_trades:
                running_pnl += (trade.pnl or 0)
                
                # Update peak
                if running_pnl > peak_pnl:
                    peak_pnl = running_pnl
                
                # Calculate drawdown from peak
                drawdown = peak_pnl - running_pnl
                
                if drawdown > max_drawdown:
                    max_drawdown = drawdown
            
            return max_drawdown
            
        except Exception as e:
            logger.error(f"Drawdown calculation error: {e}")
            return 0.0
    
    def get_performance_metrics(self, start_date=None, end_date=None):
        """
        Calculate comprehensive performance metrics
        
        Args:
            start_date: Start date for analysis (defaults to 30 days ago)
            end_date: End date for analysis (defaults to today)
            
        Returns:
            dict: Performance metrics
        """
        try:
            if end_date is None:
                end_date = datetime.now().date()
            if start_date is None:
                start_date = end_date - timedelta(days=30)
            
            # Get all closed trades in period
            trades = TradeInfo.query.filter(
                TradeInfo.date >= start_date,
                TradeInfo.date <= end_date,
                TradeInfo.status == 'CLOSED'
            ).all()
            
            if not trades:
                return self._empty_metrics()
            
            # Basic metrics
            total_trades = len(trades)
            winning_trades = [t for t in trades if (t.pnl or 0) > 0]
            losing_trades = [t for t in trades if (t.pnl or 0) < 0]
            
            win_count = len(winning_trades)
            loss_count = len(losing_trades)
            
            win_rate = (win_count / total_trades * 100) if total_trades > 0 else 0
            
            # P&L metrics
            total_pnl = sum([t.pnl or 0 for t in trades])
            avg_win = sum([t.pnl for t in winning_trades]) / win_count if win_count > 0 else 0
            avg_loss = sum([t.pnl for t in losing_trades]) / loss_count if loss_count > 0 else 0
            
            # Risk-reward ratio
            profit_factor = abs(avg_win / avg_loss) if avg_loss != 0 else 0
            
            # Sharpe ratio (simplified - daily returns)
            daily_returns = self._calculate_daily_returns(trades)
            sharpe_ratio = self._calculate_sharpe_ratio(daily_returns)
            
            # Max drawdown
            max_drawdown = self._calculate_max_drawdown(trades)
            
            # Average holding time
            avg_holding_time = self._calculate_avg_holding_time(trades)
            
            # Best and worst trades
            best_trade = max(trades, key=lambda t: t.pnl or 0)
            worst_trade = min(trades, key=lambda t: t.pnl or 0)
            
            # Consecutive wins/losses
            max_consecutive_wins, max_consecutive_losses = self._calculate_streaks(trades)
            
            return {
                'period': {
                    'start_date': start_date.isoformat(),
                    'end_date': end_date.isoformat(),
                    'days': (end_date - start_date).days + 1
                },
                'trades': {
                    'total': total_trades,
                    'wins': win_count,
                    'losses': loss_count,
                    'win_rate': round(win_rate, 2)
                },
                'pnl': {
                    'total': round(total_pnl, 2),
                    'average_per_trade': round(total_pnl / total_trades, 2) if total_trades > 0 else 0,
                    'average_win': round(avg_win, 2),
                    'average_loss': round(avg_loss, 2),
                    'profit_factor': round(profit_factor, 2),
                    'best_trade': round(best_trade.pnl or 0, 2),
                    'worst_trade': round(worst_trade.pnl or 0, 2)
                },
                'risk_metrics': {
                    'max_drawdown': round(max_drawdown, 2),
                    'sharpe_ratio': round(sharpe_ratio, 2),
                    'max_consecutive_wins': max_consecutive_wins,
                    'max_consecutive_losses': max_consecutive_losses
                },
                'timing': {
                    'avg_holding_time_minutes': round(avg_holding_time, 2)
                }
            }
            
        except Exception as e:
            logger.error(f"Performance metrics calculation error: {e}")
            return self._empty_metrics()
    
    def _empty_metrics(self):
        """Return empty metrics structure"""
        return {
            'period': {'start_date': None, 'end_date': None, 'days': 0},
            'trades': {'total': 0, 'wins': 0, 'losses': 0, 'win_rate': 0},
            'pnl': {'total': 0, 'average_per_trade': 0, 'average_win': 0, 
                   'average_loss': 0, 'profit_factor': 0, 'best_trade': 0, 'worst_trade': 0},
            'risk_metrics': {'max_drawdown': 0, 'sharpe_ratio': 0, 
                           'max_consecutive_wins': 0, 'max_consecutive_losses': 0},
            'timing': {'avg_holding_time_minutes': 0}
        }
    
    def _calculate_daily_returns(self, trades):
        """Calculate daily returns from trades"""
        try:
            # Group trades by date
            trades_by_date = {}
            for trade in trades:
                date_key = trade.date.isoformat()
                if date_key not in trades_by_date:
                    trades_by_date[date_key] = []
                trades_by_date[date_key].append(trade.pnl or 0)
            
            # Calculate daily P&L
            daily_pnl = [sum(pnls) for pnls in trades_by_date.values()]
            
            # Convert to returns (percentage of starting balance)
            daily_returns = [pnl / self.starting_balance * 100 for pnl in daily_pnl]
            
            return daily_returns
            
        except Exception as e:
            logger.error(f"Daily returns calculation error: {e}")
            return []
    
    def _calculate_sharpe_ratio(self, daily_returns):
        """
        Calculate Sharpe ratio (annualized)
        Assumes risk-free rate of 6% annually
        """
        try:
            if not daily_returns or len(daily_returns) < 2:
                return 0.0
            
            returns_array = np.array(daily_returns)
            
            # Mean daily return
            mean_return = np.mean(returns_array)
            
            # Standard deviation of daily returns
            std_return = np.std(returns_array)
            
            if std_return == 0:
                return 0.0
            
            # Annualize (assuming 252 trading days)
            risk_free_rate_daily = 0.06 / 252  # 6% annual / 252 days
            
            sharpe = (mean_return - risk_free_rate_daily) / std_return * np.sqrt(252)
            
            return sharpe
            
        except Exception as e:
            logger.error(f"Sharpe ratio calculation error: {e}")
            return 0.0
    
    def _calculate_max_drawdown(self, trades):
        """Calculate maximum drawdown across all trades"""
        try:
            sorted_trades = sorted(trades, key=lambda t: t.timestamp)
            
            running_pnl = 0
            peak_pnl = 0
            max_drawdown = 0
            
            for trade in sorted_trades:
                running_pnl += (trade.pnl or 0)
                
                if running_pnl > peak_pnl:
                    peak_pnl = running_pnl
                
                drawdown = peak_pnl - running_pnl
                
                if drawdown > max_drawdown:
                    max_drawdown = drawdown
            
            return max_drawdown
            
        except Exception as e:
            logger.error(f"Max drawdown calculation error: {e}")
            return 0.0
    
    def _calculate_avg_holding_time(self, trades):
        """Calculate average holding time in minutes"""
        try:
            holding_times = []
            
            for trade in trades:
                if trade.timestamp and hasattr(trade, 'exit_time'):
                    # If exit_time exists, calculate duration
                    duration = (trade.exit_time - trade.timestamp).total_seconds() / 60
                    holding_times.append(duration)
            
            if not holding_times:
                return 0.0
            
            return sum(holding_times) / len(holding_times)
            
        except Exception as e:
            logger.error(f"Holding time calculation error: {e}")
            return 0.0
    
    def _calculate_streaks(self, trades):
        """Calculate maximum consecutive wins and losses"""
        try:
            sorted_trades = sorted(trades, key=lambda t: t.timestamp)
            
            current_win_streak = 0
            current_loss_streak = 0
            max_win_streak = 0
            max_loss_streak = 0
            
            for trade in sorted_trades:
                pnl = trade.pnl or 0
                
                if pnl > 0:
                    current_win_streak += 1
                    current_loss_streak = 0
                    max_win_streak = max(max_win_streak, current_win_streak)
                elif pnl < 0:
                    current_loss_streak += 1
                    current_win_streak = 0
                    max_loss_streak = max(max_loss_streak, current_loss_streak)
            
            return max_win_streak, max_loss_streak
            
        except Exception as e:
            logger.error(f"Streak calculation error: {e}")
            return 0, 0
    
    def get_performance_by_regime(self, start_date=None, end_date=None):
        """
        Analyze performance by market regime
        
        Returns:
            dict: Performance breakdown by regime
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
            
            # Group by regime (extracted from entry_reason if available)
            regime_performance = {
                'TRENDING': {'trades': 0, 'pnl': 0, 'wins': 0},
                'RANGE_BOUND': {'trades': 0, 'pnl': 0, 'wins': 0},
                'HIGH_VOLATILITY': {'trades': 0, 'pnl': 0, 'wins': 0},
                'UNKNOWN': {'trades': 0, 'pnl': 0, 'wins': 0}
            }
            
            for trade in trades:
                # Try to extract regime from entry_reason
                regime = 'UNKNOWN'
                # This would need to be stored separately in future
                
                regime_performance[regime]['trades'] += 1
                regime_performance[regime]['pnl'] += (trade.pnl or 0)
                if (trade.pnl or 0) > 0:
                    regime_performance[regime]['wins'] += 1
            
            # Calculate win rates
            for regime in regime_performance:
                total = regime_performance[regime]['trades']
                if total > 0:
                    regime_performance[regime]['win_rate'] = round(
                        regime_performance[regime]['wins'] / total * 100, 2
                    )
                else:
                    regime_performance[regime]['win_rate'] = 0
            
            return regime_performance
            
        except Exception as e:
            logger.error(f"Regime performance calculation error: {e}")
            return {}
    
    def generate_daily_summary(self, date=None):
        """
        Generate end-of-day summary report
        
        Args:
            date: Date to summarize (defaults to today)
            
        Returns:
            str: Formatted summary message
        """
        try:
            if date is None:
                date = datetime.now().date()
            
            # Update stats first
            self.update_daily_stats(date)
            
            # Get trades
            trades = TradeInfo.query.filter(
                TradeInfo.date == date,
                TradeInfo.status == 'CLOSED'
            ).all()
            
            if not trades:
                return f"📊 *Daily Summary - {date}*\n\nNo trades executed today."
            
            # Calculate metrics
            total_trades = len(trades)
            wins = len([t for t in trades if (t.pnl or 0) > 0])
            losses = len([t for t in trades if (t.pnl or 0) < 0])
            total_pnl = sum([t.pnl or 0 for t in trades])
            win_rate = (wins / total_trades * 100) if total_trades > 0 else 0
            
            # Best and worst
            best_trade = max(trades, key=lambda t: t.pnl or 0)
            worst_trade = min(trades, key=lambda t: t.pnl or 0)
            
            # Format message
            emoji = "🟢" if total_pnl > 0 else "🔴" if total_pnl < 0 else "⚪"
            
            summary = f"""📊 *Daily Summary - {date}*

{emoji} *Total P&L:* ₹{total_pnl:+.2f}

📈 *Trades:* {total_trades}
   • Wins: {wins}
   • Losses: {losses}
   • Win Rate: {win_rate:.1f}%

💰 *Best Trade:* ₹{best_trade.pnl or 0:+.2f} ({best_trade.trading_symbol})
📉 *Worst Trade:* ₹{worst_trade.pnl or 0:+.2f} ({worst_trade.trading_symbol})

⏱ *Average P&L per Trade:* ₹{total_pnl / total_trades:+.2f}
"""
            
            return summary
            
        except Exception as e:
            logger.error(f"Daily summary generation error: {e}")
            return f"Error generating daily summary: {e}"
