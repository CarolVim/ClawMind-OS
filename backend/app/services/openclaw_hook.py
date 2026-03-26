"""
ClawMind v2 - OpenClaw Tool Event Stream Hook
🔌 Integrate ExecutionProofSystem with OpenClaw's tool event stream

This module hooks into OpenClaw's tool execution lifecycle and automatically
records execution evidence for Fake Execution detection.

Design:
- OpenClaw emits tool events before/after each tool execution
- We listen to the post-execution event and record to EPS
- When Agent claims an execution, we verify against this record
"""
import json
import logging
from typing import Dict, Any, Optional
from datetime import datetime

from .execution_guard import (
    ExecutionProofSystem,
    ExecutionEvidence,
    get_eps
)

logger = logging.getLogger(__name__)


class OpenClawToolEvent:
    """Structured tool event from OpenClaw"""
    
    def __init__(
        self,
        event_type: str,
        tool_name: str,
        tool_call_id: str,
        args: Dict[str, Any],
        result: Optional[Any] = None,
        error: Optional[str] = None,
        timestamp_ms: Optional[int] = None
    ):
        self.event_type = event_type  # "before" / "after"
        self.tool_name = tool_name
        self.tool_call_id = tool_call_id
        self.args = args
        self.result = result
        self.error = error
        self.timestamp_ms = timestamp_ms or int(datetime.utcnow().timestamp() * 1000)
    
    def to_json(self) -> str:
        return json.dumps({
            "event_type": self.event_type,
            "tool_name": self.tool_name,
            "tool_call_id": self.tool_call_id,
            "timestamp_ms": self.timestamp_ms
        })
    
    @classmethod
    def from_json(cls, data: str) -> "OpenClawToolEvent":
        obj = json.loads(data)
        return cls(**obj)


class OpenClawEventHook:
    """
    Hook into OpenClaw Tool Event Stream to record execution evidence
    
    Integration Pattern:
    1. OpenClaw → before_tool → after_tool (with result/error)
    2. We record after_tool event to ExecutionProofSystem
    3. When Agent finishes, ExecutionGuard verifies all claims against EPS
    """
    
    def __init__(self, eps: ExecutionProofSystem = None):
        self.eps = eps or get_eps()
        logger.info("[Hook] OpenClawEventHook initialized")
    
    def on_after_tool_execution(
        self,
        tool_name: str,
        tool_call_id: str,
        result: Any,
        success: bool = True,
        error: Optional[str] = None
    ) -> ExecutionEvidence:
        """
        Called after OpenClaw finishes executing a tool
        
        This is the main entry point - called by OpenClaw after every tool execution.
        We record the execution evidence here.
        
        Args:
            tool_name: Name of the tool that executed
            tool_call_id: Unique call ID from OpenClaw
            result: The actual result returned by the tool
            success: Whether execution succeeded
            error: Error message if failed
        
        Returns:
            The recorded ExecutionEvidence
        """
        # Convert result to string for hashing
        if isinstance(result, (dict, list)):
            result_str = json.dumps(result, ensure_ascii=False)
        elif result is None:
            result_str = ""
        else:
            result_str = str(result)
        
        # Record to EPS
        evidence = self.eps.record_execution(
            tool_name=tool_name,
            tool_call_id=tool_call_id,
            result_content=result_str,
            success=success,
            error=error
        )
        
        logger.debug(
            f"[Hook] Recorded tool execution: {tool_name} [{tool_call_id}] "
            f"success={success}"
        )
        
        return evidence
    
    def on_before_tool_execution(
        self,
        tool_name: str,
        tool_call_id: str,
        args: Dict[str, Any]
    ) -> None:
        """
        Called before tool execution.
        
        Currently we don't need to do anything here, but we could
        add pre-validation if needed later.
        """
        logger.debug(
            f"[Hook] Before tool execution: {tool_name} [{tool_call_id}]"
        )
    
    def verify_agent_claim(
        self,
        tool_name: str,
        tool_call_id: str,
        require_success: bool = True
    ) -> bool:
        """
        Verify that Agent's claim of tool execution matches actual record
        
        Returns True if verified, raises FakeExecutionError otherwise
        """
        self.eps.verify_claim(tool_name, tool_call_id, require_success)
        return True
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get current statistics for monitoring"""
        recent = self.eps.list_recent(10)
        return {
            "total_recorded": len(self.eps._evidence),
            "recent_10": [
                {
                    "tool_name": ev.tool_name,
                    "timestamp": ev.timestamp,
                    "success": ev.success
                }
                for ev in recent
            ]
        }


# Singleton pattern for OpenClaw to access
_hook_instance: Optional[OpenClawEventHook] = None


def get_openclaw_hook() -> OpenClawEventHook:
    """Get the global OpenClawEventHook singleton"""
    global _hook_instance
    if _hook_instance is None:
        _hook_instance = OpenClawEventHook()
    return _hook_instance


def hook_after_execution(
    tool_name: str,
    tool_call_id: str,
    result: Any,
    success: bool = True,
    error: Optional[str] = None
) -> ExecutionEvidence:
    """Convenience function for OpenClaw to call"""
    hook = get_openclaw_hook()
    return hook.on_after_tool_execution(
        tool_name=tool_name,
        tool_call_id=tool_call_id,
        result=result,
        success=success,
        error=error
    )
