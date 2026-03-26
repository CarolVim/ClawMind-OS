"""
Hallucination Attack Tests
幻觉攻击测试 —— 验证系统能正确拦截各种幻觉攻击
"""
import pytest
from app.services.execution_guard import FakeExecutionError


def test_claim_without_tool_execution(guard):
    """
    攻击1: Agent 声称完成了finish_task，但实际上没有执行
    → 应该被拦截
    """
    agent_claim = {
        "finish_task": "finish_1"
    }
    
    with pytest.raises(FakeExecutionError):
        guard.capability_validator.verify_all_evidence(agent_claim)


def test_fake_thinking_step_detected(guard, eps):
    """
    攻击2: Agent 声称执行了思维步骤，但实际上没有记录证据
    → 应该被拦截
    """
    executed = {
        "thinking_step:澄清目标": "step_0_澄清目标"
    }
    
    # 我们声称执行了，但eps里没有证据 → 应该被拦截
    with pytest.raises(FakeExecutionError):
        guard.capability_validator.verify_all_evidence(executed)
