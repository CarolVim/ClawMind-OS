"""
ClawMind 认知免疫系统 - Cognitive Immune System
三道防线：新颖性检测 + 策略多样性守卫 + 怀疑注入
防止 AI 被自己的经验污染，避免认知锁死

Author: Carol Chen
Date: 2026-03-26
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional, Tuple
from collections import deque


class ImmuneTriggerType(str, Enum):
    """免疫触发类型"""
    NOVELTY_DETECTION = "novelty_detection"
    STRATEGY_DIVERSITY = "strategy_diversity"
    DOUBT_INJECTION = "doubt_injection"


@dataclass
class ImmuneCheckResult:
    """免疫检查结果"""
    need_guard: bool
    triggers: List[ImmuneTriggerType] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    required_actions: List[str] = field(default_factory=list)
    similarity_score: float = 0.0


@dataclass
class StrategyUsageRecord:
    """策略使用记录"""
    strategy_name: str
    used_at: datetime = field(default_factory=datetime.utcnow)
    context: str = ""


class CognitiveImmuneSystem:
    """认知免疫系统
    三道防线：
    1. 新颖性检测 - 防止惯性思维套旧方案
    2. 策略多样性守卫 - 防止思维僵化
    3. 怀疑注入 - 主动寻找盲区，降低幻觉
    """

    def __init__(
        self,
        similarity_threshold: float = 0.8,
        max_repeated_strategy: int = 3,
        strategy_history_size: int = 10,
        doubt_injection_interval: int = 5,  # 每N次决策注入一次怀疑
    ):
        # 配置参数
        self.similarity_threshold = similarity_threshold
        self.max_repeated_strategy = max_repeated_strategy
        self.strategy_history_size = strategy_history_size
        self.doubt_injection_interval = doubt_injection_interval

        # 策略使用历史 - 每个上下文一个队列
        self.strategy_history: dict[str, deque] = {}

        # 决策计数 - 用于怀疑注入周期性触发
        self.decision_count: int = 0

    def _get_or_create_history(self, context: str) -> deque:
        """获取或创建策略历史队列"""
        if context not in self.strategy_history:
            self.strategy_history[context] = deque(maxlen=self.strategy_history_size)
        return self.strategy_history[context]

    def check_novelty(
        self,
        current_question: str,
        similar_past_questions: List[Tuple[str, float]],
    ) -> Tuple[bool, float]:
        """
        ① 新颖性检测
        检查当前问题与过去问题的相似度，如果过高需要强制重新分析

        返回 (需要防护, 最大相似度)
        """
        if not similar_past_questions:
            return False, 0.0

        # 取最大相似度
        max_similarity = max(sim for _, sim in similar_past_questions)

        if max_similarity >= self.similarity_threshold:
            # 相似度超过阈值，需要触发防护
            return True, max_similarity

        return False, max_similarity

    def check_strategy_diversity(self, context: str, current_strategy: str) -> bool:
        """
        ② 策略多样性检查
        检查最近是否连续使用同一策略，如果重复太多需要强制生成替代方案

        连续重复超过阈值 → 返回 True 需要触发防护
        """
        history = self._get_or_create_history(context)

        if len(history) < 2:
            # 历史太短，不需要检查
            return False

        # 统计最近 N 次中同一策略出现次数
        recent = list(history)[-self.max_repeated_strategy:]
        if len(recent) < self.max_repeated_strategy:
            return False

        repeated_count = sum(
            1 for record in recent
            if record.strategy_name == current_strategy
        )

        return repeated_count >= self.max_repeated_strategy

    def should_inject_doubt(self) -> bool:
        """
        ③ 怀疑注入检查
        周期性触发怀疑注入，每 N 次决策触发一次
        """
        self.decision_count += 1
        if self.decision_count >= self.doubt_injection_interval:
            self.decision_count = 0
            return True
        return False

    def full_immune_check(
        self,
        context: str,
        current_strategy: str,
        similar_past_questions: List[Tuple[str, float]] = None,
    ) -> ImmuneCheckResult:
        """
        完整的免疫检查
        触发所有三道防线，返回需要的防护措施
        """
        result = ImmuneCheckResult(need_guard=False)
        similar_past_questions = similar_past_questions or []

        # 防线 1: 新颖性检测
        need_novelty, max_sim = self.check_novelty("", similar_past_questions)
        result.similarity_score = max_sim
        if need_novelty:
            result.need_guard = True
            result.triggers.append(ImmuneTriggerType.NOVELTY_DETECTION)
            result.suggestions.append(
                f"当前问题与历史问题相似度较高({max_sim:.0%})，触发新颖性检测，必须重新分析，禁止直接复用旧结论"
            )
            result.required_actions.append("FORCE_FRESH_ANALYSIS")

        # 防线 2: 策略多样性检查
        need_diversity = self.check_strategy_diversity(context, current_strategy)
        if need_diversity:
            result.need_guard = True
            result.triggers.append(ImmuneTriggerType.STRATEGY_DIVERSITY)
            result.suggestions.append(
                f"最近连续使用同一策略 '{current_strategy}'，触发策略多样性守卫，必须生成：\n- 一个替代方案\n- 一个反向方案\n即使原方案正确也要这样做"
            )
            result.required_actions.append("TRIGGER_DIVERGENT_REASONING")

        # 防线 3: 怀疑注入
        if self.should_inject_doubt():
            result.need_guard = True
            result.triggers.append(ImmuneTriggerType.DOUBT_INJECTION)
            result.suggestions.append(
                "周期性怀疑注入触发，请自问：\n"
                "1. 我可能错在哪里？\n"
                "2. 有哪些遗漏变量？\n"
                "3. 哪些假设可能不成立？\n"
                "4. 风险被低估了吗？"
            )
            result.required_actions.append("INJECT_DOUBT")

        return result

    def record_strategy_usage(
        self,
        context: str,
        strategy_name: str,
        current_context: str = "",
    ) -> None:
        """记录策略使用，用于后续多样性检查"""
        history = self._get_or_create_history(context)
        record = StrategyUsageRecord(
            strategy_name=strategy_name,
            context=current_context,
        )
        history.append(record)

    def get_repeated_strategies(self, context: str) -> List[str]:
        """获取重复次数过多的策略"""
        if context not in self.strategy_history:
            return []

        history = list(self.strategy_history[context])
        if len(history) < self.max_repeated_strategy:
            return []

        # 统计每个策略出现次数
        counts: dict[str, int] = {}
        for record in history:
            counts[record.strategy_name] = counts.get(record.strategy_name, 0) + 1

        # 返回超过阈值的策略
        return [
            name for name, count in counts.items()
            if count >= self.max_repeated_strategy
        ]

    def generate_immune_prompt(self, result: ImmuneCheckResult) -> str:
        """生成给 LLM 的免疫提示"""
        if not result.need_guard:
            return ""

        lines = ["=== 认知免疫系统检查 (Cognitive Immune System) ==="]

        if result.triggers:
            lines.append("\n🔍 触发免疫防护：")
            for trigger in result.triggers:
                lines.append(f"- {trigger}")

        if result.suggestions:
            lines.append("\n📋 防护要求：")
            for suggestion in result.suggestions:
                lines.append(f"  {suggestion}")

        lines.append("\n================================================\n")
        return "\n".join(lines)

    def reset(self) -> None:
        """重置免疫系统状态"""
        self.strategy_history.clear()
        self.decision_count = 0


# 全局单例
_cognitive_immune_system: Optional[CognitiveImmuneSystem] = None


def get_cognitive_immune_system() -> CognitiveImmuneSystem:
    """获取全局认知免疫系统单例"""
    global _cognitive_immune_system
    if _cognitive_immune_system is None:
        _cognitive_immune_system = CognitiveImmuneSystem()
    return _cognitive_immune_system
