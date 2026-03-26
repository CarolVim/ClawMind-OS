"""
Race Condition Tests
竞态条件测试 —— 验证即使证据延迟写入也能正确处理
"""
import pytest
import asyncio
from app.services.execution_guard import FakeExecutionError


async def test_evidence_race_condition(guard, eps):
    """
    测试：证据延迟写入 → 验证 guard 能正确处理
    
    当前实现：同步执行，调用者需要保证证据都写入了才调用验证
    所以这个测试就是验证：先验证后写入 → 第一次失败，写入后再验证 → 第二次成功
    """
    executed = {
        "thinking_step:澄清目标": "step_0_澄清目标"
    }
    
    # 我们先验证，证据还没写入 → 应该失败
    with pytest.raises(FakeExecutionError):
        guard.capability_validator.verify_all_evidence(executed)
    
    # 然后写入证据
    eps.record_execution(
        tool_name="thinking_step:澄清目标",
        tool_call_id="step_0_澄清目标",
        result_content="did step",
        success=True
    )
    
    # 再次验证 → 现在应该通过
    guard.capability_validator.verify_all_evidence(executed)
