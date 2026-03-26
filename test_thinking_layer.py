"""
Test Case: Thinking Layer (Cognitive Graph)
测试思维图谱功能：思维模式 + 步骤检查 + 跳步拦截

测试场景：
1. ✅ 正常执行 - 所有必需步骤都执行了 → 通过
2. ❌ 跳步 - 漏掉必需步骤 → 应该被拦截
3. ❌ 伪执行步骤 - 声称执行了步骤但没证据 → 应该被拦截
4. ✅ 内置思维模式加载 → 能正确加载
5. ✅ 从思维模式生成能力契约 → 正确生成
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from app.models.thinking_models import ThinkingPattern, ThinkingStep, get_builtin_patterns
from app.models.query_router import CapabilityContract
from app.services.execution_guard import (
    ExecutionGuard,
    FakeExecutionError,
    CapabilityViolationError,
    get_eps
)
from app.services.thinking_guard import ThinkingStepGuard, ThinkingPatternService, get_pattern_service
from app.services.openclaw_hook import OpenClawEventHook


def test_1_normal_execution():
    """Test 1: Normal execution with all required steps → should pass"""
    print("\n🧪 Test 1: 正常执行（所有必需步骤都执行了）")
    print("-" * 60)
    
    # Create fresh EPS - create new instance instead of resetting global
    from app.services.execution_guard import ExecutionProofSystem
    from app.services.execution_guard import ExecutionGuard
    eps = ExecutionProofSystem()
    guard = ExecutionGuard()
    # Override with our fresh eps
    guard.eps = eps
    guard.capability_validator.eps = eps
    if guard.thinking_guard is not None:
        guard.thinking_guard.eps = eps
    
    hook = OpenClawEventHook(eps)
    
    # Get problem decomposition pattern
    patterns = get_builtin_patterns()
    pattern = next(p for p in patterns if p.name == "问题拆解")
    
    # Generate capability contract from pattern
    contract = CapabilityContract.from_thinking_pattern(pattern)
    
    # Debug: check that thinking_pattern exists
    print(f"  Debug: contract has thinking_pattern: {hasattr(contract, 'thinking_pattern')}")
    if hasattr(contract, 'thinking_pattern'):
        print(f"  Debug: thinking_pattern = {contract.thinking_pattern.name if contract.thinking_pattern else None}")
    assert contract.thinking_pattern is not None, "contract.thinking_pattern is None"
    
    # Actually execute all required steps (OpenClaw records evidence)
    executed_tools = []
    executed_call_ids = {}  # {full_tool_name: tool_call_id}
    
    for i, step in enumerate(pattern.get_required_steps()):
        tool_name = f"thinking_step:{step.name}"
        call_id = f"step_{i}_{step.name}"
        result = f"Completed step: {step.name} for this problem"
        hook.on_after_tool_execution(
            tool_name=tool_name,
            tool_call_id=call_id,
            result=result,
            success=True
        )
        executed_tools.append(tool_name)
        executed_call_ids[tool_name] = call_id
    
    # Add finish_task
    executed_tools.append("finish_task")
    executed_call_ids["finish_task"] = "finish_1"
    hook.on_after_tool_execution(
        tool_name="finish_task",
        tool_call_id="finish_1",
        result="Task completed",
        success=True
    )
    
    # ExecutionGuard does the conversion internally now
    try:
        guard.guard(contract, executed_tools, executed_call_ids)
        print("✅ PASS: 所有必需步骤都执行了 → 通过验证")
        print(f"   思维模式: {pattern.name}，{len(pattern.get_required_steps())} 个必需步骤")
        return True
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"❌ FAIL: {str(e)}")
        return False


def test_2_missing_required_step():
    """Test 2: Missing required step → should be blocked"""
    print("\n🧪 Test 2: 跳步测试（漏掉必需步骤）")
    print("-" * 60)
    
    # Create fresh EPS
    from app.services.execution_guard import ExecutionProofSystem
    from app.services.execution_guard import ExecutionGuard
    eps = ExecutionProofSystem()
    guard = ExecutionGuard()
    guard.eps = eps
    guard.capability_validator.eps = eps
    if guard.thinking_guard is not None:
        guard.thinking_guard.eps = eps
    
    hook = OpenClawEventHook(eps)
    
    patterns = get_builtin_patterns()
    pattern = next(p for p in patterns if p.name == "问题拆解")
    contract = CapabilityContract.from_thinking_pattern(pattern)
    
    # Skip the "列出约束" step (required)
    executed_tools = []
    executed_call_ids = {}  # {full_tool_name: tool_call_id}
    
    required_steps = pattern.get_required_steps()
    # Do first step only
    first_step = required_steps[0]
    tool_name = f"thinking_step:{first_step.name}"
    call_id = f"step_0_{first_step.name}"
    hook.on_after_tool_execution(tool_name, call_id, "done", True)
    executed_tools.append(tool_name)
    executed_call_ids[tool_name] = call_id
    
    # Do remaining steps except the second (required)
    for i, step in enumerate(required_steps[2:], start=2):
        tool_name = f"thinking_step:{step.name}"
        call_id = f"step_{i}_{step.name}"
        hook.on_after_tool_execution(tool_name, call_id, f"done {step.name}", True)
        executed_tools.append(tool_name)
        executed_call_ids[tool_name] = call_id
    
    # Add finish
    executed_tools.append("finish_task")
    executed_call_ids["finish_task"] = "finish_1"
    hook.on_after_tool_execution("finish_task", "finish_1", "done", True)
    
    try:
        guard.guard(contract, executed_tools, executed_call_ids)
        print("❌ FAIL: 漏掉必需步骤应该被拦截，但通过了")
        return False
    except CapabilityViolationError as e:
        print(f"✅ PASS: 跳步被正确拦截")
        print(f"   错误信息: {e.message}")
        return True


def test_3_fake_execution():
    """Test 3: Fake execution of step → should be blocked"""
    print("\n🧪 Test 3: 伪执行测试（声称执行了步骤但没有证据）")
    print("-" * 60)
    
    from app.services.execution_guard import ExecutionProofSystem
    from app.services.execution_guard import ExecutionGuard
    eps = ExecutionProofSystem()
    guard = ExecutionGuard()
    guard.eps = eps
    guard.capability_validator.eps = eps
    if guard.thinking_guard is not None:
        guard.thinking_guard.eps = eps
    
    hook = OpenClawEventHook(eps)
    
    patterns = get_builtin_patterns()
    pattern = next(p for p in patterns if p.name == "问题拆解")
    contract = CapabilityContract.from_thinking_pattern(pattern)
    
    # Agent CLAIMS all steps are done, but doesn't actually execute the last one
    executed_tools = []
    executed_call_ids = {}
    
    for i, step in enumerate(pattern.get_required_steps()[:-1]):
        tool_name = f"thinking_step:{step.name}"
        call_id = f"step_{i}_{step.name}"
        hook.on_after_tool_execution(tool_name, call_id, f"done {step.name}", True)
        executed_tools.append(tool_name)
        executed_call_ids[tool_name] = call_id
    
    # Last step is fake - claim executed but no evidence
    last_step = pattern.get_required_steps()[-1]
    executed_tools.append(f"thinking_step:{last_step.name}")
    # 👇 This is the fake step - we add it to the list but don't record evidence
    executed_call_ids[f"thinking_step:{last_step.name}"] = f"this_never_happened"
    
    # Add finish
    executed_tools.append("finish_task")
    executed_call_ids["finish_task"] = "finish_1"
    hook.on_after_tool_execution("finish_task", "finish_1", "done", True)
    
    try:
        guard.guard(contract, executed_tools, executed_call_ids)
        print("❌ FAIL: 伪执行应该被拦截，但通过了")
        return False
    except FakeExecutionError as e:
        print(f"✅ PASS: 伪执行被正确拦截")
        print(f"   错误信息: {e.message}")
        return True


def test_4_builtin_patterns_load():
    """Test 4: Builtin patterns load correctly"""
    print("\n🧪 Test 4: 内置思维模式加载")
    print("-" * 60)
    
    service = ThinkingPatternService()
    loaded = service.list_patterns()
    
    print(f"📊 已加载 {len(loaded)} 个内置思维模式:")
    for p in loaded:
        required = len(p.get_required_steps())
        total = len(p.steps)
        print(f"   • {p.name} ({p.category}) - {required}/{total} 必需步骤")
    
    if len(loaded) == 7:
        print("✅ PASS: 所有内置模式正确加载")
        return True
    else:
        print(f"❌ FAIL: 期望 7 个，实际 {len(loaded)} 个")
        return False


def test_5_contract_from_pattern():
    """Test 5: Generate CapabilityContract from ThinkingPattern"""
    print("\n🧪 Test 5: 从思维模式生成能力契约")
    print("-" * 60)
    
    patterns = get_builtin_patterns()
    pattern = next(p for p in patterns if p.name == "Bug 排查")
    
    contract = CapabilityContract.from_thinking_pattern(pattern)
    
    print(f"📋 思维模式: {pattern.name}")
    print(f"   必需步骤: {[s.name for s in pattern.get_required_steps()]}")
    print(f"   contract.required_tools: {contract.required_tools}")
    
    expected_required = [f"thinking_step:{s.name}" for s in pattern.get_required_steps()]
    expected_required.append("finish_task")
    
    if set(contract.required_tools) == set(expected_required):
        print("✅ PASS: 正确生成了所有必需工具")
        return True
    else:
        print(f"❌ FAIL: 期望 {expected_required}, 实际 {contract.required_tools}")
        return False


def run_all_tests():
    """Run all tests"""
    print("🚀 Running Thinking Layer Test Suite (Cognitive Graph)")
    print("=" * 70)
    print("Testing: Thinking Pattern + Step Check + Fake Execution Detection")
    
    tests = [
        ("1. 正常执行", test_1_normal_execution),
        ("2. 跳步拦截", test_2_missing_required_step),
        ("3. 伪执行拦截", test_3_fake_execution),
        ("4. 内置模式加载", test_4_builtin_patterns_load),
        ("5. 契约生成", test_5_contract_from_pattern),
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
    
    print("\n" + "=" * 70)
    print(f"📊 测试总结: 总计 {len(tests)} 个测试")
    print(f"   ✅ 通过: {passed}")
    print(f"   ❌ 失败: {failed}")
    
    if failed == 0:
        print("\n🎉 ALL TESTS PASSED! Thinking Layer is working correctly.")
        print("\n💡 核心功能验证通过:")
        print("   • 思维模式能正确存储")
        print("   • 完整执行能通过验证")
        print("   • 跳步能正确拦截")
        print("   • 伪执行能正确拦截")
        print("   • 从思维模式自动生成能力契约")
    else:
        print(f"\n⚠️  {failed} 个测试失败，请检查代码")
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
