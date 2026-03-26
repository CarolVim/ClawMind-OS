"""
Test Case: Execution Guard (Fake Execution Detection)
测试伪执行检测功能

测试场景：
1. ✅ 正常执行 - 所有声称的调用都有证据 → 通过
2. ❌ 伪执行 - Agent 声称调用了工具，但实际没有证据 → 应该被拦截
3. ❌ 违规调用 - 调用了禁止的工具 → 应该被拦截
4. ❌ 缺少必需工具 - 没调用必须调用的工具 → 应该被拦截
5. ✅ OpenClaw Hook 自动记录证据 → 验证可以正常记录
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from app.services.execution_guard import (
    ExecutionProofSystem,
    ExecutionGuard,
    CapabilityContract,
    FakeExecutionError,
    CapabilityViolationError,
    get_eps
)
from app.services.openclaw_hook import (
    OpenClawEventHook,
    hook_after_execution
)

def test_1_normal_execution():
    """Test 1: Normal execution - all claims have evidence → should pass"""
    print("\n🧪 Test 1: 正常执行测试（所有调用都有证据）")
    print("-" * 50)
    
    # Create fresh instances for this test to avoid cross-test contamination
    eps = ExecutionProofSystem()
    guard = ExecutionGuard()
    # Replace the global EPS in capability_validator with our fresh one
    guard.capability_validator.eps = eps
    
    hook = OpenClawEventHook(eps)
    
    # Define capability contract for a search query that should use search
    contract = CapabilityContract(
        task_name="web_search_query",
        allowed_tools=["web_search", "finish_task"],
        required_tools=["web_search", "finish_task"],
        forbidden_tools=["memory_search", "memory_write"],
        description="Real-time query that requires web search"
    )
    
    # Simulate OpenClaw actually executing the tools
    hook.on_after_tool_execution(
        tool_name="web_search",
        tool_call_id="call_abc123",
        result="OpenClaw 最新版本是 2026.3.13",
        success=True
    )
    
    hook.on_after_tool_execution(
        tool_name="finish_task",
        tool_call_id="call_def456",
        result='{"status": "ok", "answer": "OpenClaw 最新版本是 2026.3.13"}',
        success=True
    )
    
    # Agent claims execution
    executed_tools = ["web_search", "finish_task"]
    executed_call_ids = {
        "web_search": "call_abc123",
        "finish_task": "call_def456"
    }
    
    try:
        guard.guard(contract, executed_tools, executed_call_ids)
        print("✅ PASS: 正常执行通过验证")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False


def test_2_fake_execution():
    """Test 2: Fake Execution - Agent claims but no evidence → should be blocked"""
    print("\n🧪 Test 2: 伪执行测试（Agent声称调用但没有证据）")
    print("-" * 50)
    
    # Fresh instances
    eps = ExecutionProofSystem()
    guard = ExecutionGuard()
    guard.capability_validator.eps = eps
    
    # Same contract
    contract = CapabilityContract(
        task_name="web_search_query",
        allowed_tools=["web_search", "finish_task"],
        required_tools=["web_search", "finish_task"],
        forbidden_tools=["memory_search", "memory_write"]
    )
    
    # Agent CLAIMS to have called web_search, but there's NO evidence
    # (because OpenClaw didn't actually execute it - LLM hallucinated)
    executed_tools = ["web_search", "finish_task"]
    executed_call_ids = {
        "web_search": "this_call_never_happened",  # ← 伪造的，没有证据
        "finish_task": "call_xyz789"
    }
    
    # We never recorded this call in EPS → should fail
    try:
        guard.guard(contract, executed_tools, executed_call_ids)
        print("❌ FAIL: 伪执行应该被拦截，但通过了")
        return False
    except FakeExecutionError as e:
        print(f"✅ PASS: 伪执行被正确拦截")
        print(f"   错误信息: {e.message}")
        return True


def test_3_forbidden_tool():
    """Test 3: Called forbidden tool → should be blocked"""
    print("\n🧪 Test 3: 禁止工具测试（调用了契约禁止的工具）")
    print("-" * 50)
    
    # Fresh instances
    eps = ExecutionProofSystem()
    guard = ExecutionGuard()
    guard.capability_validator.eps = eps
    hook = OpenClawEventHook(eps)
    
    contract = CapabilityContract(
        task_name="historical_query",
        allowed_tools=["memory_search", "finish_task"],
        required_tools=["memory_search", "finish_task"],
        forbidden_tools=["web_search"],
        description="Historical query that should NOT use web search"
    )
    
    # Agent actually calls forbidden tool web_search
    hook.on_after_tool_execution(
        tool_name="memory_search",
        tool_call_id="call_111",
        result='[{"content": "之前讨论过ClawMind架构", "score": 0.9}]',
        success=True
    )
    
    hook.on_after_tool_execution(
        tool_name="web_search",  # ← This is FORBIDDEN
        tool_call_id="call_222",
        result="some search result",
        success=True
    )
    
    hook.on_after_tool_execution(
        tool_name="finish_task",
        tool_call_id="call_333",
        result="Done",
        success=True
    )
    
    executed_tools = ["memory_search", "web_search", "finish_task"]
    executed_call_ids = {
        "memory_search": "call_111",
        "web_search": "call_222",
        "finish_task": "call_333"
    }
    
    try:
        guard.guard(contract, executed_tools, executed_call_ids)
        print("❌ FAIL: 禁止工具应该被拦截，但通过了")
        return False
    except CapabilityViolationError as e:
        print(f"✅ PASS: 调用禁止工具被正确拦截")
        print(f"   错误信息: {e.message}")
        return True


def test_4_missing_required_tool():
    """Test 4: Missing required tool → should be blocked"""
    print("\n🧪 Test 4: 缺少必需工具测试")
    print("-" * 50)
    
    # Fresh instances
    eps = ExecutionProofSystem()
    guard = ExecutionGuard()
    guard.capability_validator.eps = eps
    hook = OpenClawEventHook(eps)
    
    contract = CapabilityContract(
        task_name="entity_extraction",
        allowed_tools=["entity_extract", "finish_task"],
        required_tools=["entity_extract", "finish_task"],  # BOTH required
        forbidden_tools=[]
    )
    
    # Agent only called finish_task but forgot entity_extract
    hook.on_after_tool_execution(
        tool_name="finish_task",
        tool_call_id="call_done",
        result="{}",
        success=True
    )
    
    executed_tools = ["finish_task"]
    executed_call_ids = {
        "finish_task": "call_done"
    }
    
    try:
        guard.guard(contract, executed_tools, executed_call_ids)
        print("❌ FAIL: 缺少必需工具应该被拦截，但通过了")
        return False
    except CapabilityViolationError as e:
        print(f"✅ PASS: 缺少必需工具被正确拦截")
        print(f"   错误信息: {e.message}")
        return True


def test_5_openclaw_hook_integration():
    """Test 5: OpenClaw Hook records statistics correctly"""
    print("\n🧪 Test 5: OpenClaw Hook 统计功能测试")
    print("-" * 50)
    
    # Fresh instance
    eps = ExecutionProofSystem()
    hook = OpenClawEventHook(eps)
    
    # Record a few executions
    hook.on_after_tool_execution("tool1", "id1", "result1", True)
    hook.on_after_tool_execution("tool2", "id2", "result2", True)
    
    stats = hook.get_statistics()
    print(f"📊 Statistics: total_recorded={stats['total_recorded']}")
    
    if stats["total_recorded"] >= 2:
        print("✅ PASS: Hook correctly records executions")
        return True
    else:
        print("❌ FAIL: Hook didn't record correctly")
        return False


def test_6_from_query_classification():
    """Test 6: Auto-generate CapabilityContract from QueryClassification"""
    print("\n🧪 Test 6: 从 QueryClassification 自动生成 CapabilityContract 测试")
    print("-" * 50)
    
    from app.models.query_router import QueryClassification, QueryCategory
    from app.models.query_router import CapabilityContract
    
    # REAL_TIME category → should forbid memory
    classification = QueryClassification(
        category=QueryCategory.REAL_TIME,
        confidence=0.95,
        reasoning="匹配关键词'最新' '新闻'",
        keywords_matched=["最新", "新闻"],
        should_use_search=True,
        should_use_memory=False
    )
    
    contract = CapabilityContract.from_query_classification(
        classification,
        task_name="test_realtime_query"
    )
    
    print(f"📋 Contract for REAL_TIME:")
    print(f"   allowed_tools: {contract.allowed_tools}")
    print(f"   required_tools: {contract.required_tools}")
    print(f"   forbidden_tools: {contract.forbidden_tools}")
    
    # Check expectations
    expected_allowed = ["web_search"]
    expected_required = ["web_search", "finish_task"]
    expected_forbidden = ["memory_search", "memory_write"]
    
    if (set(contract.allowed_tools) == set(expected_allowed) and
        set(contract.required_tools) == set(expected_required) and
        set(contract.forbidden_tools) == set(expected_forbidden)):
        print("✅ PASS: REAL_TIME contract generated correctly")
        return True
    else:
        print("❌ FAIL: Contract generation incorrect")
        return False


def run_all_tests():
    """Run all tests and report results"""
    print("🚀 Running Execution Guard Test Suite")
    print("=" * 60)
    print("Testing: Fake Execution Detection + Capability Contract Validation")
    
    tests = [
        ("1. 正常执行", test_1_normal_execution),
        ("2. 伪执行检测", test_2_fake_execution),
        ("3. 禁止工具拦截", test_3_forbidden_tool),
        ("4. 必需工具检查", test_4_missing_required_tool),
        ("5. OpenClaw Hook 集成", test_5_openclaw_hook_integration),
        ("6. 从分类生成契约", test_6_from_query_classification),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"💥 Exception in {name}: {str(e)}")
            failed += 1
    
    print("\n" + "=" * 60)
    print(f"📊 测试总结: 总计 {len(tests)} 个测试")
    print(f"   ✅ 通过: {passed}")
    print(f"   ❌ 失败: {failed}")
    
    if failed == 0:
        print("\n🎉 ALL TESTS PASSED! Execution Guard is working correctly.")
        print("\n💡 核心功能验证通过:")
        print("   • 伪执行检测能正确拦截 LLM 声称但未实际调用")
        print("   • 能力契约能正确检查允许/必需/禁止工具")
        print("   • OpenClaw Hook 能正确记录执行证据")
        print("   • 能从查询分类自动生成能力契约")
    else:
        print(f"\n⚠️  {failed} 个测试失败，请检查代码")
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
