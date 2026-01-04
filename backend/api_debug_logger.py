"""
API Debug Logger - Logs all API requests and responses for debugging
"""
import json
import logging
from datetime import datetime
from functools import wraps
from flask import request, jsonify

logger = logging.getLogger(__name__)

class APIDebugLogger:
    def __init__(self, log_file='api_responses.log'):
        self.log_file = log_file
        
    def log_api_call(self, endpoint, method, request_data, response_data, status_code):
        """Log API call details to file"""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'endpoint': endpoint,
            'method': method,
            'request': request_data,
            'response': response_data,
            'status_code': status_code
        }
        
        with open(self.log_file, 'a') as f:
            f.write(json.dumps(log_entry, indent=2, default=str) + '\n' + '='*80 + '\n')
        
        logger.info(f"API Call: {method} {endpoint} -> {status_code}")
        
    def log_angel_api_call(self, api_name, request_params, response_data):
        """Log Angel One API calls"""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'api': f'Angel One - {api_name}',
            'request': request_params,
            'response': response_data
        }
        
        with open('angel_api_responses.log', 'a') as f:
            f.write(json.dumps(log_entry, indent=2, default=str) + '\n' + '='*80 + '\n')

# Global instance
api_logger = APIDebugLogger()

def log_api_endpoint(f):
    """Decorator to log API endpoint calls"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Get request data
        request_data = {}
        if request.is_json:
            request_data = request.get_json()
        elif request.form:
            request_data = dict(request.form)
        elif request.args:
            request_data = dict(request.args)
            
        # Call the actual endpoint
        response = f(*args, **kwargs)
        
        # Extract response data and status
        if isinstance(response, tuple):
            response_data, status_code = response[0], response[1]
        else:
            response_data, status_code = response, 200
            
        # Log the call
        api_logger.log_api_call(
            endpoint=request.endpoint,
            method=request.method,
            request_data=request_data,
            response_data=response_data.get_json() if hasattr(response_data, 'get_json') else str(response_data),
            status_code=status_code
        )
        
        return response
        
    return decorated_function
