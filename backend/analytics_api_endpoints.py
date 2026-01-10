"""
Analytics and Performance API Endpoints
Add these routes to app.py
"""

from flask import jsonify, request
from trade_analytics import TradeAnalytics
from performance_tracker import PerformanceTracker
from correlation_analyzer import CorrelationAnalyzer
from datetime import datetime, timedelta

# Initialize modules
analytics = TradeAnalytics()
performance = PerformanceTracker()
correlation = CorrelationAnalyzer()

@app.route('/api/analytics/performance', methods=['GET'])
def get_performance_metrics():
    """
    Get comprehensive performance metrics
    Query params: start_date, end_date (optional, format: YYYY-MM-DD)
    """
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        if start_date:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if end_date:
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        metrics = performance.get_performance_metrics(start_date, end_date)
        
        return jsonify({
            'success': True,
            'data': metrics
        })
        
    except Exception as e:
        logger.error(f"Performance metrics API error: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/analytics/equity-curve', methods=['GET'])
def get_equity_curve():
    """Get equity curve data"""
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        if start_date:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if end_date:
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        curve = analytics.get_equity_curve(start_date, end_date)
        
        return jsonify({
            'success': True,
            'data': curve
        })
        
    except Exception as e:
        logger.error(f"Equity curve API error: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/analytics/pnl-distribution', methods=['GET'])
def get_pnl_distribution():
    """Get P&L distribution for histogram"""
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        if start_date:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if end_date:
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        distribution = analytics.get_pnl_distribution(start_date, end_date)
        
        return jsonify({
            'success': True,
            'data': distribution
        })
        
    except Exception as e:
        logger.error(f"P&L distribution API error: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/analytics/time-of-day', methods=['GET'])
def get_time_of_day_performance():
    """Get performance by hour of day"""
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        if start_date:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if end_date:
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        data = analytics.get_performance_by_time_of_day(start_date, end_date)
        
        return jsonify({
            'success': True,
            'data': data
        })
        
    except Exception as e:
        logger.error(f"Time of day API error: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/analytics/by-symbol', methods=['GET'])
def get_symbol_performance():
    """Get performance comparison between NIFTY and BANKNIFTY"""
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        if start_date:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if end_date:
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        data = analytics.get_performance_by_symbol(start_date, end_date)
        
        return jsonify({
            'success': True,
            'data': data
        })
        
    except Exception as e:
        logger.error(f"Symbol performance API error: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/analytics/by-day-of-week', methods=['GET'])
def get_day_of_week_performance():
    """Get performance by day of week"""
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        if start_date:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if end_date:
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        data = analytics.get_performance_by_day_of_week(start_date, end_date)
        
        return jsonify({
            'success': True,
            'data': data
        })
        
    except Exception as e:
        logger.error(f"Day of week API error: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/analytics/exit-reasons', methods=['GET'])
def get_exit_reason_breakdown():
    """Get breakdown of trades by exit reason"""
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        if start_date:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if end_date:
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        data = analytics.get_exit_reason_breakdown(start_date, end_date)
        
        return jsonify({
            'success': True,
            'data': data
        })
        
    except Exception as e:
        logger.error(f"Exit reason API error: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/analytics/daily-summary', methods=['GET'])
def get_daily_summary():
    """Get daily summary report"""
    try:
        date_str = request.args.get('date')
        
        if date_str:
            date = datetime.strptime(date_str, '%Y-%m-%d').date()
        else:
            date = datetime.now().date()
        
        summary = performance.generate_daily_summary(date)
        
        return jsonify({
            'success': True,
            'data': {
                'summary': summary,
                'date': date.isoformat()
            }
        })
        
    except Exception as e:
        logger.error(f"Daily summary API error: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/analytics/regime-performance', methods=['GET'])
def get_regime_performance():
    """Get performance by market regime"""
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        if start_date:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if end_date:
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        data = performance.get_performance_by_regime(start_date, end_date)
        
        return jsonify({
            'success': True,
            'data': data
        })
        
    except Exception as e:
        logger.error(f"Regime performance API error: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/correlation/status', methods=['GET'])
def get_correlation_status():
    """Get current NIFTY-BANKNIFTY correlation"""
    try:
        # This would need access to current price data
        # For now, return placeholder
        return jsonify({
            'success': True,
            'data': {
                'correlation': 0.75,
                'status': correlation.get_correlation_status(0.75),
                'message': 'Correlation data requires live price feeds'
            }
        })
        
    except Exception as e:
        logger.error(f"Correlation status API error: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
