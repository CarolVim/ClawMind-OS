"""
ClawMind v2 - Performance Monitoring Middleware

Tracks request latency, throughput, and system health.
"""
import time
import logging
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


class PerformanceMiddleware(BaseHTTPMiddleware):
    """
    Middleware to track request performance metrics.
    
    Features:
    - Request latency tracking
    - Request/response logging
    - Error rate monitoring
    - Performance threshold alerts
    """
    
    def __init__(
        self,
        app,
        slow_request_threshold: float = 1.0,  # seconds
        log_requests: bool = True
    ):
        super().__init__(app)
        self.slow_request_threshold = slow_request_threshold
        self.log_requests = log_requests
        
        # Performance metrics
        self.request_count = 0
        self.error_count = 0
        self.total_latency = 0.0
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Process request and track performance metrics.
        """
        start_time = time.time()
        self.request_count += 1
        
        # Extract request info
        method = request.method
        path = request.url.path
        client_ip = request.client.host if request.client else "unknown"
        
        try:
            # Process request
            response = await call_next(request)
            
            # Calculate latency
            latency = time.time() - start_time
            self.total_latency += latency
            
            # Log request
            if self.log_requests:
                status_code = response.status_code
                log_level = logging.WARNING if status_code >= 400 else logging.INFO
                
                logger.log(
                    log_level,
                    f"{method} {path} - {status_code} - {latency:.3f}s - {client_ip}"
                )
            
            # Alert on slow requests
            if latency > self.slow_request_threshold:
                logger.warning(
                    f"Slow request detected: {method} {path} took {latency:.3f}s "
                    f"(threshold: {self.slow_request_threshold}s)"
                )
            
            return response
            
        except Exception as e:
            # Track errors
            self.error_count += 1
            latency = time.time() - start_time
            
            logger.error(
                f"Request failed: {method} {path} - {latency:.3f}s - {str(e)}",
                exc_info=True
            )
            
            raise
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        Get current performance metrics.
        
        Returns:
            Dictionary with metrics:
            - request_count: Total requests processed
            - error_count: Total errors
            - error_rate: Error rate as percentage
            - avg_latency: Average latency in seconds
            - slow_request_threshold: Current threshold
        """
        avg_latency = (
            self.total_latency / self.request_count
            if self.request_count > 0
            else 0.0
        )
        
        error_rate = (
            (self.error_count / self.request_count) * 100
            if self.request_count > 0
            else 0.0
        )
        
        return {
            "request_count": self.request_count,
            "error_count": self.error_count,
            "error_rate": round(error_rate, 2),
            "avg_latency": round(avg_latency, 3),
            "slow_request_threshold": self.slow_request_threshold
        }


# Convenience factory function
def create_performance_middleware(
    slow_request_threshold: float = 1.0,
    log_requests: bool = True
) -> type:
    """
    Factory function to create performance middleware with custom settings.
    
    Args:
        slow_request_threshold: Threshold in seconds for slow request warnings
        log_requests: Whether to log all requests
        
    Returns:
        Configured PerformanceMiddleware class
    """
    class ConfiguredPerformanceMiddleware(PerformanceMiddleware):
        def __init__(self, app):
            super().__init__(
                app,
                slow_request_threshold=slow_request_threshold,
                log_requests=log_requests
            )
    
    return ConfiguredPerformanceMiddleware