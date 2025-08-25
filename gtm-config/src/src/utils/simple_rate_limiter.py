"""
Simple Rate Limiter Implementation
Provides rate limiting functionality for FastAPI endpoints
"""

import time
from collections import defaultdict, deque
from typing import Dict, Deque
from fastapi import HTTPException, Request
import logging

logger = logging.getLogger(__name__)


class SimpleRateLimiter:
    """Simple in-memory rate limiter"""
    
    def __init__(self):
        self.requests: Dict[str, Deque[float]] = defaultdict(deque)
    
    def is_allowed(self, key: str, max_requests: int, window_seconds: int) -> bool:
        """
        Check if request is allowed based on rate limit
        
        Args:
            key: Unique identifier for the client (IP, user ID, etc.)
            max_requests: Maximum number of requests allowed
            window_seconds: Time window in seconds
            
        Returns:
            bool: True if request is allowed, False otherwise
        """
        now = time.time()
        window_start = now - window_seconds
        
        # Clean old requests outside the window
        while self.requests[key] and self.requests[key][0] < window_start:
            self.requests[key].popleft()
        
        # Check if we're under the limit
        if len(self.requests[key]) < max_requests:
            self.requests[key].append(now)
            return True
        
        return False
    
    def get_remaining_requests(self, key: str, max_requests: int, window_seconds: int) -> int:
        """Get remaining requests for a client"""
        now = time.time()
        window_start = now - window_seconds
        
        # Clean old requests
        while self.requests[key] and self.requests[key][0] < window_start:
            self.requests[key].popleft()
        
        return max(0, max_requests - len(self.requests[key]))


# Global rate limiter instance
rate_limiter = SimpleRateLimiter()


def get_client_ip(request: Request) -> str:
    """Extract client IP from request"""
    # Try to get real IP from headers (for proxy setups)
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip
    
    # Fallback to client host
    return request.client.host if request.client else "unknown"


def simple_rate_limit(max_requests: int, window_seconds: int):
    """
    Simple rate limiting decorator
    
    Args:
        max_requests: Maximum number of requests allowed
        window_seconds: Time window in seconds
    """
    def decorator(func):
        import functools
        
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            # Find the request parameter
            request = None
            
            # Check if request is in kwargs
            if 'request' in kwargs:
                request = kwargs['request']
            else:
                # Check if request is in args
                for arg in args:
                    if isinstance(arg, Request):
                        request = arg
                        break
            
            if not request:
                # If no request found, just call the function
                return await func(*args, **kwargs)
            
            client_ip = get_client_ip(request)
            
            if not rate_limiter.is_allowed(client_ip, max_requests, window_seconds):
                remaining = rate_limiter.get_remaining_requests(client_ip, max_requests, window_seconds)
                logger.warning(f"Rate limit exceeded for {client_ip}. Remaining requests: {remaining}")
                raise HTTPException(
                    status_code=429,
                    detail={
                        "error": "Rate limit exceeded",
                        "message": f"Too many requests. Limit: {max_requests} per {window_seconds} seconds",
                        "remaining_requests": remaining,
                        "retry_after": window_seconds
                    }
                )
            
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator


# Predefined rate limit configurations
RATE_LIMITS = {
    "strict": (10, 60),      # 10 requests per minute
    "moderate": (30, 60),    # 30 requests per minute
    "lenient": (60, 60),     # 60 requests per minute
    "very_lenient": (100, 60), # 100 requests per minute
}


def apply_simple_rate_limit(limit_type: str = "moderate"):
    """
    Apply predefined rate limit
    
    Args:
        limit_type: One of "strict", "moderate", "lenient", "very_lenient"
    """
    if limit_type not in RATE_LIMITS:
        raise ValueError(f"Invalid rate limit type: {limit_type}")
    
    max_requests, window_seconds = RATE_LIMITS[limit_type]
    return simple_rate_limit(max_requests, window_seconds)
