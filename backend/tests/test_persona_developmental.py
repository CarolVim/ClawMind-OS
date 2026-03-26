"""
测试 人格稳定性 + 成长性记忆 模块

Author: Carol Chen
Date: 2026-03-26
"""

import pytest
from app.services.persona import (
    DEFAULT_CLAWMIND_PERSONA,
    PersonaManager,
    PersonaKernel,
    PersonaValidator,
    get_persona_manager,
)
from app.services.developmental_memory import (
    DevelopmentalMemory,
    ExperienceNode,
    ExperienceType,
    OutcomeType,
    get_developmental_memory,
)


class TestPersonaStability:
    """测试人格稳定性模块"""

    def test_default_persona_three_locks(self):
        """测试默认人格包含三层锁定"""
        kernel = DEFAULT_CLAWMIND_PERSONA

        # ① Role Lock
        assert kernel.identity is not None
        assert kernel.role_description is not None

        # ② Decision Style Lock
        assert kernel.decision_style is not None
        assert "结构化" in kernel.decision_style

        # ③ Boundary Lock
        assert len(kernel.allowed_behavior) > 0
        assert len(kernel.forbidden_behavior) > 0
        assert "重复汇报" in " ".join(kernel.forbidden_behavior)

    def test_persona_manager_default(self):
        """测试人格管理器默认初始化"""
        manager = PersonaManager()
        kernel = manager.get_persona_kernel()
        assert kernel == DEFAULT_CLAWMIND_PERSONA

    def test_persona_validator_allowed_output(self):
        """测试验证器通过合法输出"""
        manager = PersonaManager()
        output = """
# 问题分析

1. 明确问题
2. 拆解分析
3. 方案框架

这里是结构化分析...
"""
        result = manager.validate_output(output, "REPORT")
        assert result.passed
        assert len(result.violations) == 0

    def test_persona_validator_forbidden_behavior(self):
        """测试验证器拦截包含禁止行为关键词的输出"""
        manager = PersonaManager()
        # 文本中包含关键词"过度鼓励"
        output = """
这就是我的回答，我认为过度鼓励是好的。
"""
        result = manager.validate_output(output, "REPORT")
        # 检查是否检测到过度鼓励
        assert any("过度鼓励" in v for v in result.violations)

    def test_persona_validator_deteccts_repetition(self):
        """测试检测重复汇报"""
        manager = PersonaManager()
        output = "今天完成了架构设计，重复汇报同一内容是不对的"
        result = manager.validate_output(output, "REPORT")
        # 检查是否检测到重复汇报
        assert any("重复汇报" in v for v in result.violations)

    def test_system_prompt_addition(self):
        """测试生成系统提示附加内容"""
        manager = get_persona_manager()
        prompt = manager.get_system_prompt_addition()
        assert "人格一致性承诺" in prompt
        assert "我是谁" in prompt
        assert "我绝对不做" in prompt


class TestDevelopmentalMemory:
    """测试成长性记忆模块"""

    def test_create_identity_experience(self):
        """测试创建身份经验节点"""
        dm = DevelopmentalMemory()
        exp = dm.create_experience(
            experience_type=ExperienceType.IDENTITY,
            context="user_profile",
            user_id="user-1",
            user_pattern="用户偏工程系统思维",
            strategy_used="identity_learning",
            outcome=OutcomeType.POSITIVE,
            confidence=0.9,
        )
        assert exp.id is not None
        assert exp.experience_type == ExperienceType.IDENTITY
        assert exp.user_pattern == "用户偏工程系统思维"
        assert exp.success_rate == 1.0

    def test_create_interaction_experience(self):
        """测试创建互动经验节点"""
        dm = DevelopmentalMemory()
        exp = dm.record_interaction_feedback(
            user_id="user-1",
            context="daily_report",
            interaction_pattern="用户讨厌重复汇报",
            outcome=OutcomeType.NEGATIVE,
            confidence=0.8,
        )
        assert exp.experience_type == ExperienceType.INTERACTION
        assert exp.outcome == OutcomeType.NEGATIVE

    def test_create_strategy_experience(self):
        """测试创建策略经验节点"""
        dm = DevelopmentalMemory()
        exp = dm.record_strategy_outcome(
            user_id="user-1",
            context="architecture_design",
            user_pattern="系统级设计",
            strategy_used="分阶段实现",
            outcome=OutcomeType.POSITIVE,
            confidence=0.8,
        )
        assert exp.experience_type == ExperienceType.STRATEGY
        assert exp.strategy_used == "分阶段实现"
        assert exp.success_rate == 1.0

    def test_update_experience_outcome(self):
        """测试更新经验结果，成功率统计正确"""
        dm = DevelopmentalMemory()
        exp = dm.create_experience(
            ExperienceType.STRATEGY,
            "test",
            "user-1",
            "pattern",
            "strategy",
            OutcomeType.POSITIVE,
            0.8,
        )
        assert exp.positive_count == 1
        assert exp.success_rate == 1.0

        # 第二次也成功
        dm.update_experience_outcome(exp.id, OutcomeType.POSITIVE, 0.9)
        assert exp.positive_count == 2
        assert exp.success_rate == 1.0

        # 第三次失败
        dm.update_experience_outcome(exp.id, OutcomeType.NEGATIVE, 0.7)
        assert exp.negative_count == 1
        assert exp.success_rate == 2 / 3

    def test_build_user_profile(self):
        """测试从经验构建用户画像"""
        dm = DevelopmentalMemory()
        user_id = "user-1"

        # 记录身份模式
        dm.record_identity_pattern(user_id, "用户偏工程系统思维", 0.9)

        # 记录互动反馈
        dm.record_interaction_feedback(user_id, "output", "喜欢结构化输出", OutcomeType.POSITIVE, 0.8)
        dm.record_interaction_feedback(user_id, "output", "讨厌重复汇报", OutcomeType.NEGATIVE, 0.9)
        dm.record_interaction_feedback(user_id, "output", "偏好简洁", OutcomeType.POSITIVE, 0.8)

        # 记录策略结果
        dm.record_strategy_outcome(user_id, "planning", "system_architecture", "分阶段推进", OutcomeType.POSITIVE, 0.8)
        dm.record_strategy_outcome(user_id, "coding", "system_architecture", "先写测试再实现", OutcomeType.POSITIVE, 0.9)

        profile = dm.build_user_profile(user_id)

        assert profile.user_id == user_id
        assert profile.cognitive_style == "用户偏工程系统思维"
        assert profile.prefers_structured_output is True
        assert profile.hates_repetition is True
        assert profile.prefers_conciseness is True
        assert len(profile.successful_strategies) == 2

    def test_get_reasoning_adjustment(self):
        """测试生成推理调整提示"""
        dm = DevelopmentalMemory()
        user_id = "user-1"

        dm.record_identity_pattern(user_id, "用户偏工程系统思维", 0.9)
        dm.record_interaction_feedback(user_id, "output", "讨厌重复汇报", OutcomeType.NEGATIVE, 0.9)

        adjustment = dm.get_reasoning_adjustment(user_id, "architecture_design")

        assert "成长性记忆调整" in adjustment
        assert "用户认知风格: 用户偏工程系统思维" in adjustment
        assert "用户讨厌重复" in adjustment

    def test_get_matching_experiences_sorted_by_success(self):
        """测试经验按成功率排序返回"""
        dm = DevelopmentalMemory()
        user_id = "user-1"

        exp1 = dm.record_strategy_outcome(user_id, "ctx", "p1", "s1", OutcomeType.POSITIVE, 0.8)  # 1/1 = 100%
        dm.update_experience_outcome(exp1.id, OutcomeType.NEGATIVE, 0.8)  # 1/2 = 50%

        exp2 = dm.record_strategy_outcome(user_id, "ctx", "p2", "s2", OutcomeType.POSITIVE, 0.8)
        exp2 = dm.record_strategy_outcome(user_id, "ctx", "p2", "s2", OutcomeType.POSITIVE, 0.8)
        # 2/2 = 100%

        matched = dm.get_matching_experiences(user_id, "ctx", limit=2)
        # 成功率高的排在前面
        assert len(matched) == 2
        # 第二个经验成功率更高，应该排在前面
        assert matched[0].success_rate >= matched[1].success_rate

    def test_confidence_decay_with_multiple_updates(self):
        """测试置信度平滑，新证据不直接覆盖，做加权平均"""
        dm = DevelopmentalMemory()
        exp = dm.create_experience(
            ExperienceType.IDENTITY,
            "ctx",
            "user-1",
            "pattern",
            "strategy",
            OutcomeType.POSITIVE,
            0.5,
        )
        assert exp.confidence == 0.5

        # 第二次更新置信度 0.9
        exp.update_outcome(OutcomeType.POSITIVE, 0.9)
        # 应该是 (0.5 * 1 + 0.9) / 2 = 0.7
        assert abs(exp.confidence - 0.7) < 0.001

        # 第三次更新置信度 1.0
        exp.update_outcome(OutcomeType.POSITIVE, 1.0)
        # (0.7 * 2 + 1.0) / 3 = 2.4 / 3 = 0.8
        assert abs(exp.confidence - 0.8) < 0.001

    def test_full_developmental_flow(self):
        """完整成长性记忆流程测试"""
        dm = get_developmental_memory()
        user_id = "test-user-full-flow"

        # 1. 首次互动，系统记录经验
        dm.record_identity_pattern(user_id, "专家用户，不需要基础解释", 0.7)
        dm.record_interaction_feedback(user_id, "output", "喜欢简洁，讨厌冗长解释", OutcomeType.POSITIVE, 0.8)
        dm.record_strategy_outcome(user_id, "architecture", "expert", "先给结论再给细节", OutcomeType.POSITIVE, 0.9)

        # 2. 下次互动前，获取推理调整
        adjustment = dm.get_reasoning_adjustment(user_id, "architecture")

        # 应该包含学习到的调整
        assert "专家用户" in adjustment or "专家" in adjustment
        assert "偏好简洁" in adjustment
        assert "先给结论再给细节" in adjustment

        # 3. 用户反馈正面结果，强化记忆
        profile = dm.build_user_profile(user_id)
        assert profile.cognitive_style is not None
        assert len(profile.successful_strategies) == 1
        assert profile.successful_strategies[0][1] == 1.0
