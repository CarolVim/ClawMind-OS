"""
ClawMind v2 - Execution Guard (Fake Execution Detection)
🔒 Execution Proof System (EPS) - 伪执行检测防护核心模块

Principle:
> No Tool Result = No Execution
> Don't trust LLM claims, only trust system event stream

Architecture:
Agent Output
    ↓
Execution Guard ⭐
    ↓
Validator Layer

This module enforces that:
1. Every claimed tool execution has actual evidence from the tool event stream
2. LLM cannot fake execution by just saying "I did it"
3. Maintains source of truth: system log >> LLM output
"""
import hashlib
import logging
import time
from dataclasses import dataclass, asdict
from typing import Optional, List, Dict, Any
from datetime import datetime

from app.core.exceptions import ClawMindException
from app.models.query_router import CapabilityContract

logger = logging.getLogger(__name__)


class FakeExecutionError(ClawMindException):
    """Fake Execution detected - LLM claimed execution but no evidence found"""
    
    def __init__(self, tool_name: str, tool_call_id: str, details: Optional[Dict[str, Any]] = None):
        message = (
            f"❌ Fake Execution detected: LLM claimed to call tool '{tool_name}' "
            f"(call_id={tool_call_id}) but no execution evidence found in event stream."
        )
        super().__init__(
            message=message,
            code="FAKE_EXECUTION",
            details=details or {
                "tool_name": tool_name,
                "tool_call_id": tool_call_id
            }
        )


class CapabilityViolationError(ClawMindException):
    """Capability Contract violated - called forbidden tool or missed required tool"""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="CAPABILITY_VIOLATION",
            details=details
        )


@dataclass
class ExecutionEvidence:
    """ Unified execution evidence structure
    
    Source of Truth: comes from OpenClaw tool event stream, NOT from LLM output
    """
    tool_name: str           # Name of the tool that was called
    tool_call_id: str        # Unique call ID from tool invocation
    result_hash: str         # Hash of the tool result (for integrity check)
    result_size: int         # Size of result in bytes
    timestamp: float         # Execution timestamp (UTC)
    success: bool            # Whether tool execution succeeded
    error: Optional[str] = None  # Error message if failed
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    def compute_result_hash(self, result_content: str) -> str:
        """Compute integrity hash of tool result"""
        return hashlib.sha256(result_content.encode('utf-8')).hexdigest()[:16]


class ExecutionProofSystem:
    """
    Execution Proof System (EPS) - Maintains all execution evidence
    
    Responsibilities:
    1. Record actual tool executions from event stream
    2. Verify claimed executions against recorded evidence
    3. Reject any execution that doesn't have proof
    """
    
    def __init__(self):
        self._evidence: Dict[str, ExecutionEvidence] = {}
        logger.info("[EPS] ExecutionProofSystem initialized")
    
    def record_execution(
        self,
        tool_name: str,
        tool_call_id: str,
        result_content: str,
        success: bool = True,
        error: Optional[str] = None
    ) -> ExecutionEvidence:
        """Record an actual tool execution from event stream"""
        timestamp = time.time()
        evidence = ExecutionEvidence(
            tool_name=tool_name,
            tool_call_id=tool_call_id,
            result_hash="",
            result_size=len(result_content),
            timestamp=timestamp,
            success=success,
            error=error
        )
        evidence.result_hash = evidence.compute_result_hash(result_content)
        self._evidence[tool_call_id] = evidence
        
        logger.info(
            f"[EPS] Recorded execution: tool={tool_name} call_id={tool_call_id} "
            f"size={evidence.result_size} success={success}"
        )
        return evidence
    
    def has_evidence(self, tool_call_id: str) -> bool:
        """Check if evidence exists for this call"""
        return tool_call_id in self._evidence
    
    def get_evidence(self, tool_call_id: str) -> Optional[ExecutionEvidence]:
        """Get evidence by call_id"""
        return self._evidence.get(tool_call_id)
    
    def verify_claim(
        self,
        tool_name: str,
        tool_call_id: str,
        require_success: bool = True
    ) -> ExecutionEvidence:
        """
        Verify that a claimed execution actually happened.
        Raises FakeExecutionError if verification fails.
        """
        evidence = self.get_evidence(tool_call_id)
        
        if evidence is None:
            raise FakeExecutionError(
                tool_name=tool_name,
                tool_call_id=tool_call_id
            )
        
        if evidence.tool_name != tool_name:
            raise FakeExecutionError(
                tool_name=tool_name,
                tool_call_id=tool_call_id,
                details={"actual_tool": evidence.tool_name}
            )
        
        if require_success and not evidence.success:
            raise FakeExecutionError(
                tool_name=tool_name,
                tool_call_id=tool_call_id,
                details={"execution_failed": True, "error": evidence.error}
            )
        
        logger.debug(
            f"[EPS] Verification passed: tool={tool_name} call_id={tool_call_id}"
        )
        return evidence
    
    def list_recent(self, limit: int = 20) -> List[ExecutionEvidence]:
        """List most recent executions"""
        sorted_evidences = sorted(
            self._evidence.values(),
            key=lambda x: x.timestamp,
            reverse=True
        )
        return sorted_evidences[:limit]
    
    def clear_old(self, max_age_seconds: float = 3600) -> int:
        """Clear old evidences to prevent memory leak"""
        now = time.time()
        to_remove = [
            call_id for call_id, ev in self._evidence.items()
            if now - ev.timestamp > max_age_seconds
        ]
        for call_id in to_remove:
            del self._evidence[call_id]
        
        if to_remove:
            logger.info(f"[EPS] Cleared {len(to_remove)} old evidences")
        return len(to_remove)


@dataclass
class CapabilityContract:
    """
    Agent Capability Contract - Defines what tools an Agent can/cannot call
    """
    task_name: str
    allowed_tools: List[str]       # Tools that are allowed to be called
    required_tools: List[str]      # Tools that MUST be called (enforced)
    forbidden_tools: List[str]     # Tools that are NOT allowed
    description: Optional[str] = None


class CapabilityValidator:
    """
    Capability Contract Validator - Enforces the capability contract
    
    Checks:
    1. No forbidden tools were called
    2. All required tools were called and have evidence
    3. Only allowed tools were called
    """
    
    def __init__(self, eps: ExecutionProofSystem = None):
        self.eps = eps or get_eps()
    
    def validate(
        self,
        contract: CapabilityContract,
        executed_tools: List[str],
        executed_call_ids: Dict[str, str]
    ) -> None:
        """
        Validate execution against capability contract
        
        Args:
            contract: The capability contract
            executed_tools: List of tool names that were actually called
            executed_call_ids: Dict[tool_name, tool_call_id] of executed tools
        
        Raises:
            CapabilityViolationError: if validation fails
        """
        # Check 1: Required tools must all be present
        for required in contract.required_tools:
            if required not in executed_tools:
                raise CapabilityViolationError(
                    f"❌ Capability violation: Missing REQUIRED tool '{required}' "
                    f"for task '{contract.task_name}'"
                )
            # Also must have valid execution evidence
            call_id = executed_call_ids.get(required)
            if not call_id or not self.eps.has_evidence(call_id):
                raise CapabilityViolationError(
                    f"❌ Capability violation: Required tool '{required}' "
                    f"was claimed but has no execution evidence"
                )
            # Must have succeeded
            self.eps.verify_claim(required, call_id, require_success=True)
        
        # Check 2: No forbidden tools were called
        for executed in executed_tools:
            if executed in contract.forbidden_tools:
                raise CapabilityViolationError(
                    f"❌ Capability violation: Called FORBIDDEN tool '{executed}' "
                    f"for task '{contract.task_name}'"
                )
        
        # Check 3: Only allowed tools can be called
        for executed in executed_tools:
            if contract.allowed_tools and executed not in contract.allowed_tools:
                raise CapabilityViolationError(
                    f"❌ Capability violation: Called tool '{executed}' "
                    f"which is not in allowed list for task '{contract.task_name}'"
                )
        
        logger.info(
            f"[EPS] Capability validation passed: task={contract.task_name} "
            f"executed={len(executed_tools)} tools"
        )
    
    def verify_all_evidence(
        self,
        executed_call_ids: Dict[str, str]
    ) -> None:
        """Verify that all executed tools have valid evidence
        
        Args:
            executed_call_ids: Dict[tool_name, tool_call_id]
            self.eps.get_evidence gets evidence by tool_call_id (key in eps is tool_call_id)
        """
        for tool_name, call_id in executed_call_ids.items():
            # tool_name is the full tool name like "thinking_step:xxx"
            # key in eps is call_id, so we verify against call_id
            self.eps.verify_claim(tool_name, call_id, require_success=True)


class ExecutionGuard:
    """
    Main Entry Point - The top-level execution guard
    
    Pipeline:
    1. Agent outputs claim of execution
    2. ExecutionGuard verifies all claims against EPS
    3. Any fake execution → rejected immediately
    4. Then passes to CapabilityValidator for contract check
    5. 🆕 Then checks Thinking Steps if there's a thinking pattern
    6. Only after all checks → proceeds to next layer (Validator Layer)
    """
    
    def __init__(self):
        self.eps = ExecutionProofSystem()
        self.capability_validator = CapabilityValidator(self.eps)
        # Delay import to avoid circular dependency
        from app.services.thinking_guard import get_thinking_guard
        self.thinking_guard = get_thinking_guard()
    
    def guard(
        self,
        contract: CapabilityContract,
        executed_tools: List[str],
        executed_call_ids: Dict[str, str]
    ) -> None:
        """
        Main guard entry point
        
        Raises:
            FakeExecutionError: if any execution has no evidence
            CapabilityViolationError: if capability contract violated
        """
        # Step 1: Verify all executions have evidence (Fake Execution check)
        self.capability_validator.verify_all_evidence(executed_call_ids)
        
        # Step 2: Validate against capability contract
        self.capability_validator.validate(
            contract,
            executed_tools,
            executed_call_ids
        )
        
        # Step 3: Validate thinking steps if pattern selected
        if contract.thinking_pattern and contract.required_thinking_steps:
            # Delay import to avoid circular dependency
            from app.services.thinking_guard import ThinkingStepGuard
            thinking_guard = ThinkingStepGuard(self.eps)
            
            # executed_call_ids here is {full_tool_name: tool_call_id}
            # We need to convert it to {step_name: tool_call_id} for ThinkingGuard
            executed_step_ids = {}
            for full_tool_name, call_id in executed_call_ids.items():
                if full_tool_name.startswith("thinking_step:"):
                    step_name = full_tool_name[len("thinking_step:"):]
                    executed_step_ids[step_name] = call_id
                elif full_tool_name == "finish_task":
                    # finish_task doesn't need conversion to step name
                    pass
            
            thinking_guard.verify_with_contract(contract, executed_step_ids)
        
        logger.info("[EPS] All guards passed ✓")


# Global singleton
_eps_instance: Optional[ExecutionProofSystem] = None


def get_eps() -> ExecutionProofSystem:
    """Get the global ExecutionProofSystem singleton"""
    global _eps_instance
    if _eps_instance is None:
        _eps_instance = ExecutionProofSystem()
    return _eps_instance


def get_execution_guard() -> ExecutionGuard:
    """Get the global ExecutionGuard singleton"""
    return ExecutionGuard()
