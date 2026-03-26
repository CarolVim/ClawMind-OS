"""
ClawMind 能量模型 - Energy Model
AI Operating System 核心：能量调度决定什么时候思考，什么时候沉默

核心思想：
- 默认不思考，必要时才思考
- 每种行为都消耗能量
- 能量有限，低能量自动进入简化模式
- 重要性低于阈值不激活，直接沉默

Author: Carol Chen
Date: 2026-03-26
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional, Tuple
from collections import deque


class BehaviorType(str, Enum):
    """行为类型 → 能量消耗"""
    SIMPLE_ANSWER = "simple_answer"    # 简单回答
    DEEP_REASONING = "deep_reasoning"  # 深度推理
    TOOL_CALL = "tool_call"            # 调用工具
    MULTI_AGENT_CALL = "multi_agent"   # 多Agent协作
    REPORTING = "reporting"            # 进度汇报
    PLANNING = "planning"              # 规划
    REFLECTION = "reflection"          # 反思


# 标准能量消耗表
ENERGY_COST: dict[BehaviorType, int] = {
    BehaviorType.SIMPLE_ANSWER: 5,
    BehaviorType.REPORTING: 8,
    BehaviorType.PLANNING: 15,
    BehaviorType.DEEP_REASONING: 15,
    BehaviorType.TOOL_CALL: 20,
    BehaviorType.REFLECTION: 25,
    BehaviorType.MULTI_AGENT_CALL: 30,
}


class EnergyState(str, Enum):
    """能量状态"""
    FULL = "full"          # 能量充足
    LOW = "low"            # 能量偏低
    DEPLETED = "depleted"  # 能量耗尽
    SILENCE = "silence"    # 沉默态（默认）


@dataclass
class EnergyBehaviorRecord:
    """行为能量记录"""
    behavior_type: BehaviorType
    cost: int
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class EnergyDecision:
    """能量决策结果"""
    should_activate: bool          # 是否应该激活
    should_allow_behavior: bool    # 是否允许该行为
    current_state: EnergyState
    remaining_energy: int
    energy_cost: int
    recommendation: str            # 建议
    force_simplify: bool = False    # 是否强制简化模式


class EnergyModel:
    """能量模型 - AI OS 核心调度器
    决定什么时候该思考，什么时候该沉默
    """

    def __init__(
        self,
        initial_energy: int = 100,
        low_energy_threshold: int = 30,
        activation_threshold: float = 0.3,  # 重要性低于此不激活
        energy_recovery_on_new_session: int = 100,  # 新会话恢复多少能量
        history_size: int = 20,
    ):
        # 配置
        self.initial_energy = initial_energy
        self.low_energy_threshold = low_energy_threshold
        self.activation_threshold = activation_threshold
        self.energy_recovery_on_new_session = energy_recovery_on_new_session
        self.history_size = history_size

        # 当前状态
        self._remaining_energy: int = initial_energy
        self._current_state: EnergyState = EnergyState.SILENCE
        self._behavior_history: deque = deque(maxlen=history_size)

    @property
    def remaining_energy(self) -> int:
        return self._remaining_energy

    @property
    def current_state(self) -> EnergyState:
        self._update_state()
        return self._current_state

    def _update_state(self) -> None:
        """根据剩余能量更新状态
        SILENCE 状态只有在未激活时保持，一旦激活过就按能量更新
        """
        # SILENCE 状态保持，除非已经被激活过（通过 check_activation）
        # 消耗能量不算激活，但如果已经消耗说明已经激活了
        if self._current_state == EnergyState.SILENCE and self._remaining_energy == self.initial_energy:
            return

        # 激活后或已经消耗过能量，按剩余能量更新
        if self._remaining_energy <= 0:
            self._current_state = EnergyState.DEPLETED
        elif self._remaining_energy <= self.low_energy_threshold:
            self._current_state = EnergyState.LOW
        else:
            self._current_state = EnergyState.FULL

    def check_activation(
        self,
        importance_score: float,
    ) -> Tuple[bool, str]:
        """
        检查是否应该激活系统
        importance_score: 0-1，问题重要性分数

        返回 (should_activate, reason)
        """
        if importance_score < self.activation_threshold:
            return False, f"重要性 {importance_score:.2f} 低于激活阈值 {self.activation_threshold:.2f}，保持沉默"

        if self._remaining_energy <= 0:
            return False, f"能量耗尽 ({self._remaining_energy})，无法激活"

        # 激活
        self._current_state = EnergyState.FULL if self._remaining_energy > self.low_energy_threshold else EnergyState.LOW
        return True, f"重要性足够，剩余能量 {self._remaining_energy}，激活成功"

    def check_behavior_allowed(
        self,
        behavior_type: BehaviorType,
        importance_score: float = 0.5,
    ) -> EnergyDecision:
        """
        检查该行为是否被允许（是否有足够能量）
        """
        cost = ENERGY_COST.get(behavior_type, 10)
        self._update_state()
        current_state = self._current_state

        # 已经耗尽，不允许
        if self._remaining_energy <= 0:
            return EnergyDecision(
                should_activate=False,
                should_allow_behavior=False,
                current_state=EnergyState.DEPLETED,
                remaining_energy=0,
                energy_cost=cost,
                recommendation="能量耗尽，请等待新会话恢复能量",
            )

        # 能量不够，不允许高消耗行为
        if self._remaining_energy < cost:
            return EnergyDecision(
                should_activate=self._remaining_energy > 0,
                should_allow_behavior=False,
                current_state=current_state,
                remaining_energy=self._remaining_energy,
                energy_cost=cost,
                recommendation=f"剩余能量 {self._remaining_energy} 不足以承受 {behavior_type} (消耗 {cost})，请简化需求",
            )

        # 低能量状态，任何行为都强制简化
        if current_state == EnergyState.LOW:
            return EnergyDecision(
                should_activate=True,
                should_allow_behavior=True,
                current_state=current_state,
                remaining_energy=self._remaining_energy,
                energy_cost=cost,
                recommendation="能量偏低，强制进入简化模式，请给出简洁回答",
                force_simplify=True,
            )

        # 正常允许
        return EnergyDecision(
            should_activate=True,
            should_allow_behavior=True,
            current_state=current_state,
            remaining_energy=self._remaining_energy,
            energy_cost=cost,
            recommendation="能量充足，正常执行",
            force_simplify=False,
        )

    def consume_energy(
        self,
        behavior_type: BehaviorType,
    ) -> int:
        """
        消耗能量，记录行为
        返回剩余能量
        """
        cost = ENERGY_COST.get(behavior_type, 10)
        self._remaining_energy -= cost
        self._behavior_history.append(
            EnergyBehaviorRecord(behavior_type=behavior_type, cost=cost)
        )
        self._update_state()
        return self._remaining_energy

    def recover_energy(
        self,
        amount: Optional[int] = None,
    ) -> int:
        """
        恢复能量 - 新用户指令/高价值外部事件触发恢复
        """
        if amount is None:
            amount = self.energy_recovery_on_new_session
        self._remaining_energy = min(
            self._remaining_energy + amount,
            self.initial_energy,
        )
        self._update_state()
        return self._remaining_energy

    def reset(
        self,
        initial_energy: Optional[int] = None,
    ) -> None:
        """重置能量模型"""
        if initial_energy is None:
            initial_energy = self.initial_energy
        self._remaining_energy = initial_energy
        self._current_state = EnergyState.SILENCE
        self._behavior_history.clear()

    def get_energy_prompt(self, decision: EnergyDecision) -> str:
        """生成给 LLM 的能量约束提示"""
        lines = ["=== 能量模型调度 (Energy Model) ==="]
        lines.append(f"当前状态: {decision.current_state}")
        lines.append(f"剩余能量: {decision.remaining_energy} / {self.initial_energy}")

        if decision.force_simplify:
            lines.append("\n⚠️ 能量偏低，强制简化模式：")
            lines.append("  - 请给出非常简洁的回答")
            lines.append("  - 省略不必要的解释")
            lines.append("  - 只给结论，不给过程")

        if not decision.should_allow_behavior:
            lines.append(f"\n❌ 当前行为不被允许: {decision.recommendation}")
        elif decision.force_simplify:
            lines.append("")
        elif decision.current_state == EnergyState.LOW:
            lines.append("\n⚠️ 能量偏低，请控制输出长度，保持简洁")

        lines.append("\n================================================\n")
        return "\n".join(lines)

    def get_total_consumed(self) -> int:
        """获取总消耗能量"""
        return sum(record.cost for record in self._behavior_history)

    def get_behavior_statistics(self) -> dict[str, int]:
        """统计各行为能量消耗"""
        stats: dict[str, int] = {}
        for record in self._behavior_history:
            btype = record.behavior_type
            stats[btype] = stats.get(btype, 0) + record.cost
        return stats

    def should_silence(self) -> bool:
        """判断是否应该保持沉默"""
        return (
            self._current_state == EnergyState.SILENCE
            or self._remaining_energy <= 0
        )


# 全局单例会话能量模型
_energy_model: Optional[EnergyModel] = None


def get_energy_model() -> EnergyModel:
    """获取全局能量模型单例"""
    global _energy_model
    if _energy_model is None:
        _energy_model = EnergyModel()
    return _energy_model
