"""
API Rate Limiter
=================

Implements rate limiting for Angel One API to prevent "Access denied" errors.

Angel One Rate Limits:
- Historical Data API: 3 req/sec, 180 req/min, 5000 req/hour
- WebSocket: 1 connection, 500 subscriptions max
- Order APIs: 10 req/sec
- Market Data APIs: 3 req/sec

Strategy:
- Use token bucket algorithm
- Implement exponential backoff on rate limit errors
- Cache recent requests to avoid duplicates
- Queue requests when limit is reached
"""

import time
import logging
import threading
from collections import deque
from datetime import datetime, timedelta
from typing import Callable, Any, Optional

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Token bucket rate limiter with exponential backoff
    """
    
    def __init__(
        self, 
        requests_per_second: float = 2.5,  # Conservative: 2.5 req/sec (limit is 3)
        requests_per_minute: int = 150,     # Conservative: 150 req/min (limit is 180)
        requests_per_hour: int = 4500       # Conservative: 4500 req/hour (limit is 5000)
    ):
        self.requests_per_second = requests_per_second
        self.requests_per_minute = requests_per_minute
        self.requests_per_hour = requests_per_hour
        
        # Track request timestamps
        self.second_window = deque(maxlen=int(requests_per_second * 2))
        self.minute_window = deque(maxlen=requests_per_minute)
        self.hour_window = deque(maxlen=requests_per_hour)
        
        # Lock for thread safety
        self.lock = threading.Lock()
        
        # Backoff state
        self.backoff_until = None
        self.consecutive_failures = 0
        
        # Statistics
        self.total_requests = 0
        self.total_delayed = 0
        self.total_rate_limited = 0
        
    def _clean_old_timestamps(self):
        """Remove timestamps outside the time windows"""
        now = time.time()
        
        # Clean second window (keep last 1 second)
        while self.second_window and now - self.second_window[0] > 1.0:
            self.second_window.popleft()
            
        # Clean minute window (keep last 60 seconds)
        while self.minute_window and now - self.minute_window[0] > 60.0:
            self.minute_window.popleft()
            
        # Clean hour window (keep last 3600 seconds)
        while self.hour_window and now - self.hour_window[0] > 3600.0:
            self.hour_window.popleft()
    
    def _calculate_wait_time(self) -> float:
        """Calculate how long to wait before next request"""
        now = time.time()
        wait_times = []
        
        # Check if in backoff period
        if self.backoff_until and now < self.backoff_until:
            return self.backoff_until - now
        
        # Check second limit
        if len(self.second_window) >= self.requests_per_second:
            oldest = self.second_window[0]
            wait_times.append(1.0 - (now - oldest))
        
        # Check minute limit
        if len(self.minute_window) >= self.requests_per_minute:
            oldest = self.minute_window[0]
            wait_times.append(60.0 - (now - oldest))
        
        # Check hour limit
        if len(self.hour_window) >= self.requests_per_hour:
            oldest = self.hour_window[0]
            wait_times.append(3600.0 - (now - oldest))
        
        return max(wait_times) if wait_times else 0.0
    
    def acquire(self) -> float:
        """
        Acquire permission to make a request.
        Returns the time waited (in seconds).
        """
        with self.lock:
            self._clean_old_timestamps()
            
            wait_time = self._calculate_wait_time()
            
            if wait_time > 0:
                self.total_delayed += 1
                logger.warning(f"⏳ Rate limit approaching, waiting {wait_time:.2f}s")
                time.sleep(wait_time)
            
            # Record this request
            now = time.time()
            self.second_window.append(now)
            self.minute_window.append(now)
            self.hour_window.append(now)
            
            self.total_requests += 1
            
            return wait_time
    
    def report_rate_limit_error(self):
        """
        Report that a rate limit error occurred.
        Implements exponential backoff.
        """
        with self.lock:
            self.consecutive_failures += 1
            self.total_rate_limited += 1
            
            # Exponential backoff: 2^n seconds, max 60 seconds
            backoff_seconds = min(2 ** self.consecutive_failures, 60)
            self.backoff_until = time.time() + backoff_seconds
            
            logger.error(
                f"🚫 Rate limit hit! Backing off for {backoff_seconds}s "
                f"(failure #{self.consecutive_failures})"
            )
    
    def report_success(self):
        """Report successful request (resets backoff)"""
        with self.lock:
            if self.consecutive_failures > 0:
                logger.info(f"✅ Request succeeded, resetting backoff")
                self.consecutive_failures = 0
                self.backoff_until = None
    
    def get_stats(self) -> dict:
        """Get rate limiter statistics"""
        with self.lock:
            return {
                'total_requests': self.total_requests,
                'total_delayed': self.total_delayed,
                'total_rate_limited': self.total_rate_limited,
                'consecutive_failures': self.consecutive_failures,
                'current_rates': {
                    'per_second': len(self.second_window),
                    'per_minute': len(self.minute_window),
                    'per_hour': len(self.hour_window)
                },
                'limits': {
                    'per_second': self.requests_per_second,
                    'per_minute': self.requests_per_minute,
                    'per_hour': self.requests_per_hour
                }
            }


class CachedRateLimitedAPI:
    """
    Wrapper for API calls with rate limiting and caching
    """
    
    def __init__(self, rate_limiter: RateLimiter, cache_ttl: int = 60):
        self.rate_limiter = rate_limiter
        self.cache_ttl = cache_ttl  # seconds
        self.cache = {}
        self.cache_lock = threading.Lock()
    
    def _get_cache_key(self, func_name: str, args: tuple, kwargs: dict) -> str:
        """Generate cache key from function name and arguments"""
        # Simple key generation - can be improved
        return f"{func_name}:{str(args)}:{str(sorted(kwargs.items()))}"
    
    def _get_from_cache(self, cache_key: str) -> Optional[Any]:
        """Get value from cache if not expired"""
        with self.cache_lock:
            if cache_key in self.cache:
                value, timestamp = self.cache[cache_key]
                if time.time() - timestamp < self.cache_ttl:
                    logger.debug(f"📦 Cache hit: {cache_key[:50]}...")
                    return value
                else:
                    # Expired
                    del self.cache[cache_key]
        return None
    
    def _set_cache(self, cache_key: str, value: Any):
        """Store value in cache"""
        with self.cache_lock:
            self.cache[cache_key] = (value, time.time())
            
            # Clean old entries (keep cache size reasonable)
            if len(self.cache) > 1000:
                # Remove oldest 20%
                sorted_items = sorted(
                    self.cache.items(), 
                    key=lambda x: x[1][1]
                )
                for key, _ in sorted_items[:200]:
                    del self.cache[key]
    
    def call(
        self, 
        func: Callable, 
        *args, 
        use_cache: bool = True,
        max_retries: int = 3,
        **kwargs
    ) -> Any:
        """
        Make rate-limited API call with optional caching and retries
        
        Args:
            func: Function to call
            *args: Positional arguments
            use_cache: Whether to use cache
            max_retries: Maximum retry attempts on rate limit
            **kwargs: Keyword arguments
            
        Returns:
            Function result or None on failure
        """
        cache_key = self._get_cache_key(func.__name__, args, kwargs)
        
        # Try cache first
        if use_cache:
            cached = self._get_from_cache(cache_key)
            if cached is not None:
                return cached
        
        # Make API call with rate limiting and retries
        for attempt in range(max_retries):
            try:
                # Acquire rate limit permission
                wait_time = self.rate_limiter.acquire()
                
                # Make the call
                result = func(*args, **kwargs)
                
                # Success - reset backoff and cache result
                self.rate_limiter.report_success()
                
                if use_cache:
                    self._set_cache(cache_key, result)
                
                return result
                
            except Exception as e:
                error_msg = str(e).lower()
                retryable_errors = [
                    'rate', 'access denied', 'timeout', 'timed out', 
                    'connection', 'network', '503', '502', '504',
                    'internal server error'
                ]
                
                is_retryable = any(err in error_msg for err in retryable_errors)
                
                if is_retryable:
                    if 'rate' in error_msg or 'access denied' in error_msg:
                        self.rate_limiter.report_rate_limit_error()
                    
                    if attempt < max_retries - 1:
                        sleep_time = min(2 * (attempt + 1), 10)
                        logger.warning(f"🔄 Retry {attempt + 1}/{max_retries} due to error: {e}. Sleeping {sleep_time}s")
                        time.sleep(sleep_time)
                        continue
                    else:
                        logger.error(f"❌ Max retries reached for {func.__name__} after error: {e}")
                        return None
                else:
                    # Non-retryable error (e.g. 400 Bad Request)
                    logger.error(f"❌ API call failed (Non-Retryable): {e}")
                    return None
        
        return None
    
    def clear_cache(self):
        """Clear all cached data"""
        with self.cache_lock:
            self.cache.clear()
            logger.info("🗑️ Cache cleared")


# Global rate limiter instances
historical_data_limiter = RateLimiter(
    requests_per_second=2.5,  # Conservative
    requests_per_minute=150,
    requests_per_hour=4500
)

order_api_limiter = RateLimiter(
    requests_per_second=8,    # Conservative (limit is 10)
    requests_per_minute=400,
    requests_per_hour=10000
)

market_data_limiter = RateLimiter(
    requests_per_second=2.5,  # Same as historical
    requests_per_minute=150,
    requests_per_hour=4500
)


def get_historical_api() -> CachedRateLimitedAPI:
    """Get rate-limited API wrapper for historical data"""
    return CachedRateLimitedAPI(historical_data_limiter, cache_ttl=300)  # 5 min cache


def get_market_data_api() -> CachedRateLimitedAPI:
    """Get rate-limited API wrapper for market data"""
    return CachedRateLimitedAPI(market_data_limiter, cache_ttl=60)  # 1 min cache


def get_order_api() -> CachedRateLimitedAPI:
    """Get rate-limited API wrapper for order APIs"""
    return CachedRateLimitedAPI(order_api_limiter, cache_ttl=0)  # No cache for orders
