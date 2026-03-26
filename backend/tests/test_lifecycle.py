"""
测试 Agent 生命周期管理器
覆盖所有核心功能测试用例

Author: Carol Chen
Date: 2026-03-26
"""

import pytest
from app.services.lifecycle import (
    AgentPhase,
    AgentLifecycleManager,
    AutonomyLevel,
)


class TestAgentLifecycle:
    """测试 Agent 生命周期"""

    def test_create_task_default(self):
        """测试创建默认任务"""
        manager = AgentLifecycleManager()
        task = manager.create_task()

        assert task.task_id is not None
        assert task.completion_id is not None
        assert task.current_phase == AgentPhase.INIT
        assert task.autonomy_level == AutonomyLevel.L1_EXECUTION
        assert task.plan_id is None
        assert not task.verified
        assert not task.reported

    def test_create_task_with_autonomy(self):
        """测试按不同自主权创建任务"""
        manager = AgentLifecycleManager()

        task_l1 = manager.create_task(AutonomyLevel.L1_EXECUTION)
        assert task_l1.autonomy_level == AutonomyLevel.L1_EXECUTION

        task_l2 = manager.create_task(AutonomyLevel.L2_TACTICAL)
        assert task_l2.autonomy_level == AutonomyLevel.L2_TACTICAL

        task_l3 = manager.create_task(AutonomyLevel.L3_STRATEGIC)
        assert task_l3.autonomy_level == AutonomyLevel.L3_STRATEGIC

    def test_legal_transitions(self):
        """测试合法状态转移"""
        manager = AgentLifecycleManager()
        task = manager.create_task()

        # INIT → PLAN
        success, _, msg = manager.transition_task(task.task_id, AgentPhase.PLAN)
        assert success
        assert task.current_phase == AgentPhase.PLAN

        # PLAN → EXECUTE
        success, _, msg = manager.transition_task(task.task_id, AgentPhase.EXECUTE)
        assert success
        assert task.current_phase == AgentPhase.EXECUTE

        # EXECUTE → VERIFY
        success, _, msg = manager.transition_task(task.task_id, AgentPhase.VERIFY)
        assert success
        assert task.current_phase == AgentPhase.VERIFY

    def test_illegal_transitions(self):
        """测试非法状态转移被拦截"""
        manager = AgentLifecycleManager()
        task = manager.create_task()

        # INIT 直接跳 EXECUTE 应该失败
        success, _, msg = manager.transition_task(task.task_id, AgentPhase.EXECUTE)
        assert not success
        assert task.current_phase == AgentPhase.INIT

        # INIT 直接跳 REPORT 应该失败
        success, _, msg = manager.transition_task(task.task_id, AgentPhase.REPORT)
        assert not success
        assert task.current_phase == AgentPhase.INIT

    def test_no_plan_no_execution(self):
        """规则：无计划不允许执行"""
        manager = AgentLifecycleManager()
        task = manager.create_task()

        manager.transition_task(task.task_id, AgentPhase.PLAN)
        # 还没设置 plan_id
        allowed, msg = manager.check_tool_execution_allowed(task.task_id)
        assert not allowed
        assert "无计划" in msg

        # 设置 plan_id 后允许执行
        manager.set_plan(task.task_id, "plan-123")
        allowed, msg = manager.check_tool_execution_allowed(task.task_id)
        # 当前阶段还是 PLAN，所以还是不允许
        assert not allowed

        manager.transition_task(task.task_id, AgentPhase.EXECUTE)
        allowed, msg = manager.check_tool_execution_allowed(task.task_id)
        assert allowed

    def test_verified_before_report(self):
        """规则：必须验证通过才能汇报"""
        manager = AgentLifecycleManager()
        task = manager.create_task()

        # 走完流程
        manager.transition_task(task.task_id, AgentPhase.PLAN)
        manager.set_plan(task.task_id, "plan-123")
        manager.transition_task(task.task_id, AgentPhase.EXECUTE)
        manager.transition_task(task.task_id, AgentPhase.VERIFY)

        # 未验证 → 不允许汇报
        manager.set_verification_result(task.task_id, False)
        allowed, msg = manager.can_agent_report(task.task_id)
        assert not allowed

        # 验证通过 → 允许汇报
        manager.set_verification_result(task.task_id, True)
        task.current_phase = AgentPhase.REPORT
        allowed, msg = manager.can_agent_report(task.task_id)
        assert allowed

    def test_prevent_duplicate_reporting(self):
        """规则：同一个 completion_id 只允许汇报一次"""
        manager = AgentLifecycleManager()
        task = manager.create_task()

        # 走完流程到 REPORT
        manager.transition_task(task.task_id, AgentPhase.PLAN)
        manager.set_plan(task.task_id, "plan-123")
        manager.transition_task(task.task_id, AgentPhase.EXECUTE)
        manager.transition_task(task.task_id, AgentPhase.VERIFY)
        manager.set_verification_result(task.task_id, True)
        manager.transition_task(task.task_id, AgentPhase.REPORT)

        # 第一次汇报成功
        allowed, msg = manager.can_agent_report(task.task_id)
        assert allowed
        success, msg = manager.mark_reported(task.task_id)
        assert success
        assert task.current_phase == AgentPhase.IDLE
        assert task.completion_id in manager.reported_completion_ids

        # 第二次汇报被拦截
        allowed, msg = manager.can_agent_report(task.task_id)
        assert not allowed
        assert "已汇报" in msg or "已被消费" in msg

    def test_autonomy_check(self):
        """测试自主权等级检查"""
        manager = AgentLifecycleManager()

        task_l1 = manager.create_task(AutonomyLevel.L1_EXECUTION)

        # L1 允许 L1
        allowed, msg = manager.check_autonomy_allowed(task_l1.task_id, AutonomyLevel.L1_EXECUTION)
        assert allowed

        # L1 不允许 L2
        allowed, msg = manager.check_autonomy_allowed(task_l1.task_id, AutonomyLevel.L2_TACTICAL)
        assert not allowed
        assert "需要用户确认" in msg

        # L2 允许 L1/L2，不允许 L3
        task_l2 = manager.create_task(AutonomyLevel.L2_TACTICAL)
        allowed, msg = manager.check_autonomy_allowed(task_l2.task_id, AutonomyLevel.L1_EXECUTION)
        assert allowed
        allowed, msg = manager.check_autonomy_allowed(task_l2.task_id, AutonomyLevel.L2_TACTICAL)
        assert allowed
        allowed, msg = manager.check_autonomy_allowed(task_l2.task_id, AutonomyLevel.L3_STRATEGIC)
        assert not allowed

        # L3 允许所有
        task_l3 = manager.create_task(AutonomyLevel.L3_STRATEGIC)
        allowed, msg = manager.check_autonomy_allowed(task_l3.task_id, AutonomyLevel.L3_STRATEGIC)
        assert allowed

    def test_contextual_autonomy(self):
        """测试上下文感知自主权"""
        manager = AgentLifecycleManager()

        # 代码执行应该 L1
        level = manager.get_autonomy_level_for_context("code_execution")
        assert level == AutonomyLevel.L1_EXECUTION

        # 项目规划应该 L2
        level = manager.get_autonomy_level_for_context("planning")
        assert level == AutonomyLevel.L2_TACTICAL

        # 战略规划应该 L3
        level = manager.get_autonomy_level_for_context("strategic_planning")
        assert level == AutonomyLevel.L3_STRATEGIC

        # 默认返回 L1
        level = manager.get_autonomy_level_for_context("unknown")
        assert level == AutonomyLevel.L1_EXECUTION

    def test_full_happy_path(self):
        """完整成功路径测试"""
        manager = AgentLifecycleManager()

        # 1. 创建任务，INIT
        task = manager.create_task(AutonomyLevel.L2_TACTICAL)
        assert task.current_phase == AgentPhase.INIT

        # 2. INIT → PLAN
        success, _, _ = manager.transition_task(task.task_id, AgentPhase.PLAN)
        assert success

        # 3. 设置计划
        manager.set_plan(task.task_id, "plan-uuid-123")

        # 4. PLAN → EXECUTE
        success, _, _ = manager.transition_task(task.task_id, AgentPhase.EXECUTE)
        assert success

        # 5. 检查允许执行
        allowed, _ = manager.check_tool_execution_allowed(task.task_id)
        assert allowed

        # 6. EXECUTE → VERIFY
        success, _, _ = manager.transition_task(task.task_id, AgentPhase.VERIFY)
        assert success

        # 7. 验证通过
        manager.set_verification_result(task.task_id, True, "All tests passed")
        assert task.verified

        # 8. VERIFY → REPORT
        success, _, _ = manager.transition_task(task.task_id, AgentPhase.REPORT)
        assert success

        # 9. 检查允许汇报
        allowed, _ = manager.can_agent_report(task.task_id)
        assert allowed

        # 10. 标记已汇报，应该进入 IDLE
        success, _ = manager.mark_reported(task.task_id)
        assert success
        assert task.current_phase == AgentPhase.IDLE
        assert task.reported

        # 11. IDLE 只能转 INIT
        success, _, _ = manager.transition_task(task.task_id, AgentPhase.INIT)
        assert success

    def test_verify_failure_retry_path(self):
        """验证失败重试路径"""
        manager = AgentLifecycleManager()

        task = manager.create_task()
        manager.transition_task(task.task_id, AgentPhase.PLAN)
        manager.set_plan(task.task_id, "plan-123")
        manager.transition_task(task.task_id, AgentPhase.EXECUTE)
        manager.transition_task(task.task_id, AgentPhase.VERIFY)

        # 验证失败 → 可以返回 EXECUTE 重试
        manager.set_verification_result(task.task_id, False, "Execution failed")
        success, _, _ = manager.transition_task(task.task_id, AgentPhase.EXECUTE)
        assert success
        assert task.current_phase == AgentPhase.EXECUTE

    def test_cannot_complete_idle(self):
        """IDLE 后不能继续执行，必须新任务或重新 INIT"""
        manager = AgentLifecycleManager()

        task = manager.create_task()
        manager.transition_task(task.task_id, AgentPhase.PLAN)
        manager.set_plan(task.task_id, "plan-123")
        manager.transition_task(task.task_id, AgentPhase.EXECUTE)
        manager.transition_task(task.task_id, AgentPhase.VERIFY)
        manager.set_verification_result(task.task_id, True)
        manager.transition_task(task.task_id, AgentPhase.REPORT)
        manager.mark_reported(task.task_id)

        assert task.current_phase == AgentPhase.IDLE

        # IDLE → EXECUTE 非法
        success, _, _ = manager.transition_task(task.task_id, AgentPhase.EXECUTE)
        assert not success

    def test_clean_completed_tasks(self):
        """测试清理已完成任务"""
        manager = AgentLifecycleManager()

        # 创建两个任务，一个 IDLE 一个 INIT
        task1 = manager.create_task()
        manager.transition_task(task1.task_id, AgentPhase.PLAN)
        manager.set_plan(task1.task_id, "plan-1")
        manager.transition_task(task1.task_id, AgentPhase.EXECUTE)
        manager.transition_task(task1.task_id, AgentPhase.VERIFY)
        manager.set_verification_result(task1.task_id, True)
        manager.transition_task(task1.task_id, AgentPhase.REPORT)
        manager.mark_reported(task1.task_id)  # → IDLE

        task2 = manager.create_task()
        # → stays in INIT

        assert len(manager.tasks) == 2

        cleaned = manager.clean_completed_tasks()
        assert cleaned == 1
        assert len(manager.tasks) == 1
        assert task2.task_id in manager.tasks
