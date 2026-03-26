"""
Execution Proof Tests
验证执行证明系统和能力契约
"""
import pytest
from app.services.execution_guard import FakeExecutionError, CapabilityViolationError


def test_valid_execution(guard, eps):
    """正常执行 —— 所有调用都有证据 → 应该通过"""
    from app.services.openclaw_hook import OpenClawEventHook
    
    hook = OpenClawEventHook(eps)
    hook.on_after_tool_execution(
        tool_name="thinking_step",
        tool_call_id="step_0",
        result="did step",
        success=True
    )
    
    executed = {
        "thinking_step": "step_0"
    }
    
    # Should not raise
    guard.capability_validator.verify_all_evidence(executed)


def test_fake_execution_blocked(guard, eps):
    """伪执行 —— 声称执行了但没证据 → 应该被拦截"""
    
    executed = {
        "thinking_step": "step_0"
    }
    
    with pytest.raises(FakeExecutionError):
        guard.capability_validator.verify_all_evidence(executed)


def test_forbidden_tool_blocked(guard, eps):
    """调用了禁止的工具 → 应该被拦截"""
    from app.models.query_router import CapabilityContract
    from app.services.openclaw_hook import OpenClawEventHook
    
    hook = OpenClawEventHook(eps)
    hook.on_after_tool_execution(
        tool_name="memory",
        tool_call_id="m1",
        result="memory result",
        success=True
    )
    
    contract = CapabilityContract(
        task_name="test",
        forbidden_tools=["memory"]
    )
    
    executed = {
        "memory": "m1"
    }
    
    with pytest.raises(CapabilityViolationError):
        guard.capability_validator.validate(
            contract,
            ["memory"],
            executed
        )
