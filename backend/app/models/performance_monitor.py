"""
ClawMind v2 - Performance Monitoring
From algorithm engineer perspective: collect performance metrics, monitor token saving, cache hit rate, average processing time

Helpful for:
- Performance optimization validation
- Track optimization improvements over time
- Production monitoring and alerting
"""
from dataclasses import dataclass
from typing import Dict, Optional
from datetime import datetime


@dataclass
class PerformanceMetrics:
    """Performance metrics for ClawMind entity extraction"""
    total_calls: int = 0
    cache_hits: int = 0
    cache_misses: int = 0
    duplicate_detections: int = 0
    total_tokens_saved: int = 0
    total_processing_time_ms: float = 0.0
    avg_processing_time_ms: float = 0.0
    
    def record_call(self, 
                processing_time_ms: float, 
                tokens_saved: int, 
                cache_hit: bool, 
                is_duplicate: bool):
        """Record a processing call"""
        self.total_calls += 1
        self.total_tokens_saved += tokens_saved
        if cache_hit:
            self.cache_hits += 1
        if is_duplicate:
            self.duplicate_detections += 1
        
        # Update average
        if self.total_calls > 0:
            self.avg_processing_time_ms = (
                (self.avg_processing_time_ms * (self.total_calls - 1) + processing_time_ms
            ) / self.total_calls
        
        return
    
    def get_cache_hit_rate(self) -> float:
        """Get cache hit rate percentage"""
        if self.total_calls == 0:
            return 0.0
        return (self.cache_hits / self.total_calls) * 100
    
    def get_avg_processing_time(self) -> float:
        """Get average processing time in milliseconds"""
        return self.avg_processing_time_ms
    
    def get_total_tokens_saved(self) -> int:
        """Get total tokens saved"""
        return self.total_tokens_saved
    
    def get_summary(self) -> Dict[str, any]:
        """Get performance summary for reporting"""
        return {
            "total_calls": self.total_calls,
            "cache_hit_rate_pct": self.get_cache_hit_rate(),
            "avg_processing_time_ms": self.get_avg_processing_time(),
            "total_tokens_saved": self.get_total_tokens_saved(),
            "duplicate_detections": self.duplicate_detections,
            "estimated_cost_usd": self.total_tokens_saved * 0.00001  # $0.00001 per token
        }


@dataclass
class PerformanceMonitor:
    """Performance monitor for ClawMind entity extraction"""
    metrics: PerformanceMetrics = field(default_factory=PerformanceMetrics)
    enabled: bool = True
    
    def record(self, *args, **kwargs):
        """Record a processing call"""
        if self.enabled:
            self.metrics.record_call(*args, **kwargs)


@dataclass
```
