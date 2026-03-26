"""
ClawMind Agent 生命周期管理器
实现六阶段状态机 + 三层自主权控制 + 重复汇报拦截

Author: Carol Chen
Date: 2026-03-26
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional, Set
import uuid


class AgentPhase(str, Enum):
    """Agent 生命周期阶段"""
    INIT = "INIT"
    PLAN = "PLAN"
    EXECUTE = "EXECUTE"
    VERIFY = "VERIFY"
    REPORT = "REPORT"
    IDLE = "IDLE"


class AutonomyLevel(int, Enum):
    """自主权等级
    L1 - 执行控制：零自主，只执行明确任务
    L2 - 策略自主：有限自主，提方案需要确认
    L3 - 战略自主：开放自主，提建议需要确认
    """
    L1_EXECUTION = 1
    L2_TACTICAL = 2
    L3_STRATEGIC = 3


@dataclass
class CapabilityContract:
    """能力契约 - 与 Execution Guard 集成"""
    task_name: str
    allowed_tools: List[str] = field(default_factory=list)
    required_tools: List[str] = field(default_factory=list)
    forbidden_tools: List[str] = field(default_factory=list)


@dataclass
class AgentTaskLifecycle:
    """单个任务的生命周期状态"""

    # 任务标识
    task_id: str
    completion_id: str
    created_at: datetime = field(default_factory=datetime.utcnow)

    # 当前阶段
    current_phase: AgentPhase = AgentPhase.INIT

    # 自主权等级（由外部控制，不由 Agent 自己决定）
    autonomy_level: AutonomyLevel = AutonomyLevel.L1_EXECUTION

    # 计划 ID - 无计划不执行
    plan_id: Optional[str] = None

    # 验证状态
    verified: bool = False
    verification_result: Optional[str] = None

    # 是否已汇报
    reported: bool = False

    def can_transition_to(self, target_phase: AgentPhase) -> bool:
        """检查是否允许状态转移"""
        # 定义合法的状态转移顺序
        allowed_transitions = {
            AgentPhase.INIT: [AgentPhase.PLAN],
            AgentPhase.PLAN: [AgentPhase.EXECUTE],
            AgentPhase.EXECUTE: [AgentPhase.VERIFY],
            AgentPhase.VERIFY: [AgentPhase.REPORT, AgentPhase.EXECUTE, AgentPhase.IDLE],
            AgentPhase.REPORT: [AgentPhase.IDLE],
            AgentPhase.IDLE: [AgentPhase.INIT],  # 只有新任务才能从 IDLE 转出
        }

        return target_phase in allowed_transitions.get(self.current_phase, [])

    def transition_to(self, target_phase: AgentPhase) -> bool:
        """尝试状态转移，成功返回 True"""
        if not self.can_transition_to(target_phase):
            return False
        self.current_phase = target_phase
        return True

    def can_execute_tools(self) -> bool:
        """检查当前阶段是否允许调用工具"""
        return self.current_phase == AgentPhase.EXECUTE and self.plan_id is not None

    def can_report(self, reported_completion_ids: Set[str]) -> tuple[bool, str]:
        """
        检查是否允许汇报
        返回 (是否允许, 原因)
        """
        if not self.verified:
            return False, "未验证通过，不允许汇报"

        if self.reported:
            return False, "已汇报过，不允许重复汇报"

        if self.completion_id in reported_completion_ids:
            return False, f"Completion ID {self.completion_id} 已被消费，不允许重复汇报"

        if self.current_phase != AgentPhase.REPORT:
            return False, f"当前阶段 {self.current_phase} 不允许汇报"

        return True, "OK"

    def check_autonomy(self, required_level: AutonomyLevel) -> tuple[bool, str]:
        """
        检查自主权等级是否满足
        L1 不允许做 L2/L3 的决策
        """
        if self.autonomy_level >= required_level:
            return True, "OK"
        return False, f"当前自主权等级 {self.autonomy_level} < 需要的 {required_level}，需要用户确认"


class AgentLifecycleManager:
    """Agent 生命周期管理器 - 管理所有任务的生命周期"""

    def __init__(self):
        # 存储所有任务
        self.tasks: dict[str, AgentTaskLifecycle] = {}
        # 已汇报的 completion_id 集合 - 防止重复汇报
        self.reported_completion_ids: Set[str] = set()

    def create_task(
        self,
        autonomy_level: AutonomyLevel = AutonomyLevel.L1_EXECUTION
    ) -> AgentTaskLifecycle:
        """创建新任务，进入 INIT 阶段"""
        task_id = str(uuid.uuid4())
        timestamp = int(datetime.utcnow().timestamp())
        completion_id = f"{task_id}-{timestamp}"

        task = AgentTaskLifecycle(
            task_id=task_id,
            completion_id=completion_id,
            autonomy_level=autonomy_level,
            current_phase=AgentPhase.INIT,
        )
        self.tasks[task_id] = task
        return task

    def get_task(self, task_id: str) -> Optional[AgentTaskLifecycle]:
        """获取任务状态"""
        return self.tasks.get(task_id)

    def transition_task(
        self,
        task_id: str,
        target_phase: AgentPhase
    ) -> tuple[bool, Optional[AgentTaskLifecycle], str]:
        """
        尝试转移任务状态
        返回 (是否成功, 任务对象, 消息)
        """
        task = self.get_task(task_id)
        if not task:
            return False, None, f"Task {task_id} 不存在"

        if not task.can_transition_to(target_phase):
            return False, task, f"不允许从 {task.current_phase} 转移到 {target_phase}"

        success = task.transition_to(target_phase)
        return success, task, "OK"

    def set_plan(self, task_id: str, plan_id: str) -> tuple[bool, str]:
        """设置计划，转移到 PLAN 阶段完成，准备进入 EXECUTE"""
        task = self.get_task(task_id)
        if not task:
            return False, f"Task {task_id} 不存在"

        task.plan_id = plan_id
        # 从 PLAN 阶段可以转移到 EXECUTE
        return True, "OK"

    def set_verification_result(
        self,
        task_id: str,
        verified: bool,
        result: Optional[str] = None
    ) -> tuple[bool, str]:
        """设置验证结果"""
        task = self.get_task(task_id)
        if not task:
            return False, f"Task {task_id} 不存在"

        task.verified = verified
        task.verification_result = result
        return True, "OK"

    def can_agent_report(self, task_id: str) -> tuple[bool, str]:
        """检查 Agent 是否可以汇报"""
        task = self.get_task(task_id)
        if not task:
            return False, f"Task {task_id} 不存在"

        return task.can_report(self.reported_completion_ids)

    def mark_reported(self, task_id: str) -> tuple[bool, str]:
        """标记为已汇报，添加到已汇报集合，然后转移到 IDLE"""
        task = self.get_task(task_id)
        if not task:
            return False, f"Task {task_id} 不存在"

        allowed, msg = task.can_report(self.reported_completion_ids)
        if not allowed:
            return False, msg

        task.reported = True
        self.reported_completion_ids.add(task.completion_id)

        # 汇报完成转移到 IDLE
        task.transition_to(AgentPhase.IDLE)
        return True, "OK"

    def check_tool_execution_allowed(self, task_id: str) -> tuple[bool, str]:
        """检查是否允许调用工具"""
        task = self.get_task(task_id)
        if not task:
            return False, f"Task {task_id} 不存在"

        if not task.can_execute_tools():
            if task.plan_id is None:
                return False, "无计划不允许执行 (No plan, no execution)"
            return False, f"当前阶段 {task.current_phase} 不允许调用工具"

        return True, "OK"

    def check_autonomy_allowed(
        self,
        task_id: str,
        required_level: AutonomyLevel
    ) -> tuple[bool, str]:
        """检查自主权是否满足"""
        task = self.get_task(task_id)
        if not task:
            return False, f"Task {task_id} 不存在"

        return task.check_autonomy(required_level)

    def get_autonomy_level_for_context(
        self,
        context_type: str
    ) -> AutonomyLevel:
        """
        根据上下文场景自动决定自主权等级
        Contextual Autonomy 实现
        """
        # 场景映射表
        context_map = {
            # L1: 严格控制
            "code_execution": AutonomyLevel.L1_EXECUTION,
            "system_modify": AutonomyLevel.L1_EXECUTION,
            "write_memory": AutonomyLevel.L1_EXECUTION,
            "config_change": AutonomyLevel.L1_EXECUTION,
            # L2: 策略自主
            "planning": AutonomyLevel.L2_TACTICAL,
            "debugging": AutonomyLevel.L2_TACTICAL,
            "optimization": AutonomyLevel.L2_TACTICAL,
            "qa": AutonomyLevel.L2_TACTICAL,
            "daily_chat": AutonomyLevel.L2_TACTICAL,
            # L3: 战略自主
            "strategic_planning": AutonomyLevel.L3_STRATEGIC,
            "goal_realignment": AutonomyLevel.L3_STRATEGIC,
            "long_term_planning": AutonomyLevel.L3_STRATEGIC,
        }

        return context_map.get(context_type, AutonomyLevel.L1_EXECUTION)

    def is_idle(self, task_id: str) -> bool:
        """检查任务是否处于 IDLE 状态"""
        task = self.get_task(task_id)
        return task is not None and task.current_phase == AgentPhase.IDLE

    def clean_completed_tasks(self) -> int:
        """清理已完成的 IDLE 任务，返回清理数量"""
        to_remove = [
            task_id for task_id, task in self.tasks.items()
            if task.current_phase == AgentPhase.IDLE
        ]
        for task_id in to_remove:
            del self.tasks[task_id]
        return len(to_remove)


# 全局单例
_lifecycle_manager: Optional[AgentLifecycleManager] = None


def get_lifecycle_manager() -> AgentLifecycleManager:
    """获取全局生命周期管理器单例"""
    global _lifecycle_manager
    if _lifecycle_manager is None:
        _lifecycle_manager = AgentLifecycleManager()
    return _lifecycle_manager
