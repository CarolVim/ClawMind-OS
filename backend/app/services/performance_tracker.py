"""
ClawMind v2 - Performance Monitoring Integration
From developer perspective: add performance logging to all steps
"""
import logging
from dataclasses import dataclass, field
from typing import Dict, Any, Optional
import time
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class StepPerformance:
    """Performance tracking metrics for each step"""
    step_name: str
    start_time: float
    end_time: Optional[float] = None
    duration_ms: Optional[float] = None
    success: bool = True
    error: Optional[str] = None
    
    def complete(self, success: bool = True):
        """Mark step as completed"""
        self.end_time = time.time()
        self.duration_ms = (self.end_time - self.start_time) * 1000
        self.success = success
    
    def get_summary(self) -> str:
        """Get step summary"""
        if self.duration_ms is None:
            return f"{self.step_name} (running...)"
        status = "✅" if self.success else "❌"
        return f"{status} {self.step_name}: {self.duration_ms:.2f}ms"


@dataclass
class RequestPerformance:
    """Performance tracking for a complete request"""
    request_id: str
    steps: Dict[str, StepPerformance] = field(default_factory=dict)
    start_time: float = field(default_factory=time.time)
    end_time: Optional[float] = None
    total_duration_ms: Optional[float] = None
    success: bool = True
    error: Optional[str] = None
    
    def start_step(self, step_name: str) -> StepPerformance:
        """Start tracking a step"""
        step = StepPerformance(step_name=step_name, start_time=time.time())
        self.steps[step_name] = step
        logger.info(f"[PERF] {self.request_id} - Started: {step_name}")
        return step
    
    def complete_step(self, step_name: str, success: bool = True, error: Optional[str] = None):
        """Complete a step"""
        if step_name in self.steps:
            self.steps[step_name].complete(success=success)
            if not success:
                self.steps[step_name].error = error
            logger.info(f"[PERF] {self.request_id} - Failed: {step_name} - {error or 'Unknown error'}")
        else:
            logger.info(f"[PERF] {self.request_id} - Completed: {self.steps[step_name].get_summary()}")
    
    def complete(self, success: bool = True, error: Optional[str] = None):
        """Mark entire request as completed"""
        self.end_time = time.time()
        self.total_duration_ms = (self.end_time - self.start_time) * 1000
        self.success = success
        self.error = error
        
        # Log summary
        status = "✅" if success else "❌"
        logger.info(f"[PERF] {self.request_id} - {status} Request completed: {self.total_duration_ms:.2f}ms")
        
        # Log step breakdown
        for step_name, step in self.steps.items():
            logger.info(f"[PERF] {self.request_id} - Step: {step.get_summary()}")
    
    def get_summary(self) -> Dict[str, Any]:
        """Get performance summary"""
        return {
            "request_id": self.request_id,
            "total_duration_ms": self.total_duration_ms,
            "success": self.success,
            "error": self.error,
            "steps_count": len(self.steps),
            "steps": {
                name: {
                    "duration_ms": step.duration_ms,
                    "success": step.success
                }
                for name, step in self.steps.items()
            }
        }
