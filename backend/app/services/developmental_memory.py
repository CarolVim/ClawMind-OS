"""
ClawMind 成长性记忆模块 - Developmental Memory
不是存储事实，而是改变未来思考方式
三类记忆：Identity Memory + Interaction Memory + Strategy Memory
基于知识图谱存储 ExperienceNode

Author: Carol Chen
Date: 2026-03-26
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional, Tuple
import uuid
from typing_extensions import Any


class ExperienceType(str, Enum):
    """经验节点类型"""
    IDENTITY = "identity"        # Identity Memory - 用户身份/偏好理解
    INTERACTION = "interaction"  # Interaction Memory - 互动方式有效性
    STRATEGY = "strategy"        # Strategy Memory - 策略有效性


class OutcomeType(str, Enum):
    """结果类型"""
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"


@dataclass
class ExperienceNode:
    """经验节点 - 存储 User ↔ Decision Pattern ↔ Outcome"""

    # 唯一标识
    id: str

    # 经验类型
    experience_type: ExperienceType

    # 上下文
    context: str
    user_id: str

    # 模式匹配
    user_pattern: str  # 用户特征：用户偏工程系统思维
    strategy_used: str  # 使用的策略：结构化拆解
    outcome: OutcomeType  # 结果
    confidence: float  # 置信度 0-1

    # 时间戳
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    # 统计信息
    occurrence_count: int = 1  # 发生次数
    positive_count: int = 0
    negative_count: int = 0

    def update_outcome(self, outcome: OutcomeType, confidence: float) -> None:
        """更新结果统计"""
        self.occurrence_count += 1
        self.confidence = (self.confidence * (self.occurrence_count - 1) + confidence) / self.occurrence_count
        if outcome == OutcomeType.POSITIVE:
            self.positive_count += 1
        elif outcome == OutcomeType.NEGATIVE:
            self.negative_count += 1
        self.updated_at = datetime.utcnow()

    @property
    def success_rate(self) -> float:
        """计算成功率"""
        if self.occurrence_count == 0:
            return 0.0
        return self.positive_count / self.occurrence_count


@dataclass
class UserProfile:
    """用户画像 - 从经验中聚合"""

    user_id: str

    # Identity Memory - 身份理解
    cognitive_style: Optional[str] = None  # 认知风格：系统思维/直觉思维
    risk_preference: Optional[str] = None  # 风险偏好：保守/进取
    expertise_level: Optional[str] = None  # 专业水平：入门/中级/专家
    primary_goals: List[str] = field(default_factory=list)

    # Interaction Memory - 互动偏好
    prefers_structured_output: bool = True
    hates_repetition: bool = True
    prefers_conciseness: bool = True
    likes_emotional_language: bool = False

    # Strategy Memory - 成功策略统计
    successful_strategies: List[Tuple[str, float]] = field(default_factory=list)  # (strategy, success_rate)


class DevelopmentalMemory:
    """成长性记忆管理器
    不是存信息，而是改变未来推理策略
    """

    def __init__(self):
        # 内存存储（持久化到 Neo4j KG）
        self.experiences: dict[str, ExperienceNode] = {}
        self.user_profiles: dict[str, UserProfile] = {}

    def create_experience(
        self,
        experience_type: ExperienceType,
        context: str,
        user_id: str,
        user_pattern: str,
        strategy_used: str,
        outcome: OutcomeType,
        confidence: float,
    ) -> ExperienceNode:
        """创建新经验节点"""
        exp_id = str(uuid.uuid4())
        exp = ExperienceNode(
            id=exp_id,
            experience_type=experience_type,
            context=context,
            user_id=user_id,
            user_pattern=user_pattern,
            strategy_used=strategy_used,
            outcome=outcome,
            confidence=confidence,
        )
        if outcome == OutcomeType.POSITIVE:
            exp.positive_count = 1
        elif outcome == OutcomeType.NEGATIVE:
            exp.negative_count = 1
        self.experiences[exp_id] = exp
        return exp

    def get_experience(self, exp_id: str) -> Optional[ExperienceNode]:
        """获取经验节点"""
        return self.experiences.get(exp_id)

    def update_experience_outcome(
        self,
        exp_id: str,
        outcome: OutcomeType,
        confidence: float,
    ) -> Optional[ExperienceNode]:
        """更新经验节点结果"""
        exp = self.get_experience(exp_id)
        if exp:
            exp.update_outcome(outcome, confidence)
        return exp

    def get_user_experiences(
        self,
        user_id: str,
        experience_type: Optional[ExperienceType] = None,
    ) -> List[ExperienceNode]:
        """获取用户的所有经验"""
        exps = [
            exp for exp in self.experiences.values()
            if exp.user_id == user_id
        ]
        if experience_type:
            exps = [exp for exp in exps if exp.experience == experience_type]
        # 按置信度降序排序
        exps.sort(key=lambda x: x.confidence * x.success_rate, reverse=True)
        return exps

    def get_matching_experiences(
        self,
        user_id: str,
        context: str,
        limit: int = 5,
    ) -> List[ExperienceNode]:
        """根据当前上下文匹配相关经验，用于调整推理策略"""
        # 这里应该用 KG 做语义匹配
        # 简化实现：返回该用户置信度最高的经验
        exps = self.get_user_experiences(user_id)
        # 过滤掉成功率过低的
        exps = [exp for exp in exps if exp.success_rate >= 0.5]
        return exps[:limit]

    def build_user_profile(self, user_id: str) -> UserProfile:
        """从经验构建用户画像"""
        profile = self.user_profiles.get(user_id)
        if not profile:
            profile = UserProfile(user_id=user_id)

        exps = self.get_user_experiences(user_id)

        # 聚合 Identity Memory - 认知风格
        identity_exps = [e for e in exps if e.experience_type == ExperienceType.IDENTITY]
        if identity_exps:
            # 取置信度最高的
            identity_exps.sort(key=lambda x: x.confidence, reverse=True)
            top = identity_exps[0]
            profile.cognitive_style = top.user_pattern

        # 聚合 Interaction Memory - 互动偏好
        interaction_exps = [e for e in exps if e.experience_type == ExperienceType.INTERACTION]
        for exp in interaction_exps:
            if "重复" in exp.user_pattern and exp.outcome == OutcomeType.NEGATIVE:
                profile.hates_repetition = True
            if "结构化" in exp.user_pattern and exp.outcome == OutcomeType.POSITIVE:
                profile.prefers_structured_output = True
            if "简洁" in exp.user_pattern and exp.outcome == OutcomeType.POSITIVE:
                profile.prefers_conciseness = True

        # 聚合 Strategy Memory - 成功策略
        strategy_exps = [e for e in exps if e.experience_type == ExperienceType.STRATEGY]
        profile.successful_strategies = [
            (exp.strategy_used, exp.success_rate)
            for exp in strategy_exps
            if exp.success_rate >= 0.6
        ]
        # 按成功率排序
        profile.successful_strategies.sort(key=lambda x: x[1], reverse=True)

        self.user_profiles[user_id] = profile
        return profile

    def get_reasoning_adjustment(self, user_id: str, context: str) -> str:
        """生成推理策略调整提示，给 LLM"""
        profile = self.build_user_profile(user_id)
        matched_exps = self.get_matching_experiences(user_id, context)

        adjustments: List[str] = []

        # Identity 调整
        if profile.cognitive_style:
            adjustments.append(f"- 用户认知风格: {profile.cognitive_style}，调整输出深度适配")

        # Interaction 调整
        if profile.prefers_structured_output:
            adjustments.append("- 用户偏好结构化输出，使用标题、列表、表格")
        if profile.hates_repetition:
            adjustments.append("- 用户讨厌重复，同一完成事件只汇报一次")
        if profile.prefers_conciseness:
            adjustments.append("- 用户偏好简洁，减少冗余解释")
        if not profile.likes_emotional_language:
            adjustments.append("- 用户不喜欢情绪化语言，保持理性专业")

        # Strategy 调整 - 推荐成功过的策略
        if profile.successful_strategies:
            top_strategies = [s[0] for s in profile.successful_strategies[:3]]
            adjustments.append(f"- 对该用户成功过的策略: {', '.join(top_strategies)}，优先采用")

        # 经验匹配调整
        if matched_exps:
            adjustments.append("\n相关历史经验：")
            for exp in matched_exps[:3]:
                status = "✓" if exp.outcome == OutcomeType.POSITIVE else "✗"
                adjustments.append(
                    f"{status} [{exp.context}] 模式:{exp.user_pattern} 策略:{exp.strategy_used} 成功率:{exp.success_rate:.0%}"
                )

        if not adjustments:
            return ""

        header = "=== 成长性记忆调整 (基于你的历史互动经验) ===\n"
        return header + "\n".join(adjustments) + "\n========================\n"

    def record_interaction_feedback(
        self,
        user_id: str,
        context: str,
        interaction_pattern: str,
        outcome: OutcomeType,
        confidence: float = 0.8,
    ) -> ExperienceNode:
        """记录互动反馈，用于演化互动方式"""
        exp = self.create_experience(
            experience_type=ExperienceType.INTERACTION,
            context=context,
            user_id=user_id,
            user_pattern=interaction_pattern,
            strategy_used=interaction_pattern,
            outcome=outcome,
            confidence=confidence,
        )
        return exp

    def record_strategy_outcome(
        self,
        user_id: str,
        context: str,
        user_pattern: str,
        strategy_used: str,
        outcome: OutcomeType,
        confidence: float = 0.8,
    ) -> ExperienceNode:
        """记录策略结果，用于策略记忆"""
        exp = self.create_experience(
            experience_type=ExperienceType.STRATEGY,
            context=context,
            user_id=user_id,
            user_pattern=user_pattern,
            strategy_used=strategy_used,
            outcome=outcome,
            confidence=confidence,
        )
        return exp

    def record_identity_pattern(
        self,
        user_id: str,
        pattern: str,
        confidence: float = 0.8,
    ) -> ExperienceNode:
        """记录用户身份/偏好模式"""
        exp = self.create_experience(
            experience_type=ExperienceType.IDENTITY,
            context="user_profile",
            user_id=user_id,
            user_pattern=pattern,
            strategy_used="identity_learning",
            outcome=OutcomeType.POSITIVE,
            confidence=confidence,
        )
        return exp


# 全局单例
_developmental_memory: Optional[DevelopmentalMemory] = None


def get_developmental_memory() -> DevelopmentalMemory:
    """获取全局成长性记忆管理器单例"""
    global _developmental_memory
    if _developmental_memory is None:
        _developmental_memory = DevelopmentalMemory()
    return _developmental_memory
