"""
测试 认知免疫系统 - Cognitive Immune System
三道防线：新颖性检测 + 策略多样性守卫 + 怀疑注入

Author: Carol Chen
Date: 2026-03-26
"""

import pytest
from app.services.cognitive_guard import (
    CognitiveImmuneSystem,
    ImmuneTriggerType,
    get_cognitive_immune_system,
)


class TestCognitiveImmuneSystem:
    """测试认知免疫系统"""

    def test_default_init(self):
        """测试默认初始化"""
        cis = CognitiveImmuneSystem()
        assert cis.similarity_threshold == 0.8
        assert cis.max_repeated_strategy == 3
        assert cis.decision_count == 0

    def test_novelty_detection_below_threshold(self):
        """相似度低于阈值，不触发"""
        cis = CognitiveImmuneSystem(similarity_threshold=0.8)
        similar = [("old1", 0.5), ("old2", 0.7)]
        need_guard, max_sim = cis.check_novelty("", similar)
        assert not need_guard
        assert max_sim == 0.7

    def test_novelty_detection_above_threshold(self):
        """相似度高于阈值，触发防护"""
        cis = CognitiveImmuneSystem(similarity_threshold=0.8)
        similar = [("old1", 0.85), ("old2", 0.7)]
        need_guard, max_sim = cis.check_novelty("", similar)
        assert need_guard
        assert max_sim == 0.85

    def test_novelty_detection_no_history(self):
        """没有历史，不触发"""
        cis = CognitiveImmuneSystem()
        need_guard, max_sim = cis.check_novelty("", [])
        assert not need_guard
        assert max_sim == 0.0

    def test_strategy_diversity_not_enough_history(self):
        """历史不够，不触发"""
        cis = CognitiveImmuneSystem(max_repeated_strategy=3)
        context = "planning"
        cis.record_strategy_usage(context, "structured_analysis")
        cis.record_strategy_usage(context, "structured_analysis")
        # 只有两次，不够三次
        need_guard = cis.check_strategy_diversity(context, "structured_analysis")
        assert not need_guard

    def test_strategy_diversity_repeated_enough(self):
        """重复足够次数，触发防护"""
        cis = CognitiveImmuneSystem(max_repeated_strategy=3)
        context = "planning"
        cis.record_strategy_usage(context, "structured_analysis")
        cis.record_strategy_usage(context, "structured_analysis")
        cis.record_strategy_usage(context, "structured_analysis")
        # 三次重复，触发
        need_guard = cis.check_strategy_diversity(context, "structured_analysis")
        assert need_guard

    def test_strategy_diversity_mixed_strategies(self):
        """不同策略混合，不触发"""
        cis = CognitiveImmuneSystem(max_repeated_strategy=3)
        context = "planning"
        cis.record_strategy_usage(context, "structured_analysis")
        cis.record_strategy_usage(context, "brainstorming")
        cis.record_strategy_usage(context, "structured_analysis")
        need_guard = cis.check_strategy_diversity(context, "structured_analysis")
        assert not need_guard

    def test_doubt_injection_periodic(self):
        """怀疑注入周期性触发"""
        cis = CognitiveImmuneSystem(doubt_injection_interval=5)

        # 前四次不触发
        for i in range(4):
            assert not cis.should_inject_doubt()

        # 第五次触发
        assert cis.should_inject_doubt()
        # 触发后重置计数
        assert cis.decision_count == 0

        # 再四次不触发
        for i in range(4):
            assert not cis.should_inject_doubt()
        # 再第五次触发
        assert cis.should_inject_doubt()

    def test_full_immune_check_no_triggers(self):
        """完整检查，不触发任何防护"""
        cis = CognitiveImmuneSystem()
        result = cis.full_immune_check("planning", "strategy1", [])
        assert not result.need_guard
        assert len(result.triggers) == 0

    def test_full_immune_check_multiple_triggers(self):
        """完整检查，多个触发"""
        cis = CognitiveImmuneSystem(
            similarity_threshold=0.8,
            max_repeated_strategy=3,
            doubt_injection_interval=1,  # 每次都触发
        )
        context = "planning"
        strategy = "structured"

        # 三次重复
        cis.record_strategy_usage(context, strategy)
        cis.record_strategy_usage(context, strategy)
        cis.record_strategy_usage(context, strategy)

        similar = [("old", 0.9)]

        result = cis.full_immune_check(context, strategy, similar)

        assert result.need_guard
        assert len(result.triggers) == 3
        assert ImmuneTriggerType.NOVELTY_DETECTION in result.triggers
        assert ImmuneTriggerType.STRATEGY_DIVERSITY in result.triggers
        assert ImmuneTriggerType.DOUBT_INJECTION in result.triggers
        assert "FORCE_FRESH_ANALYSIS" in result.required_actions
        assert "TRIGGER_DIVERGENT_REASONING" in result.required_actions
        assert "INJECT_DOUBT" in result.required_actions

    def test_generate_immune_prompt(self):
        """生成免疫提示"""
        cis = CognitiveImmuneSystem()
        result = cis.full_immune_check(
            "planning",
            "strategy1",
            [("old", 0.9)],
        )
        prompt = cis.generate_immune_prompt(result)
        assert "认知免疫系统检查" in prompt
        assert "触发免疫防护" in prompt
        assert result.similarity_score == 0.9

    def test_generate_immune_prompt_no_guard(self):
        """不需要防护时返回空"""
        cis = CognitiveImmuneSystem()
        result = cis.full_immune_check("planning", "strategy1", [])
        prompt = cis.generate_immune_prompt(result)
        assert prompt == ""

    def test_get_repeated_strategies(self):
        """获取重复策略"""
        cis = CognitiveImmuneSystem(max_repeated_strategy=3)
        context = "planning"
        cis.record_strategy_usage(context, "a")
        cis.record_strategy_usage(context, "a")
        cis.record_strategy_usage(context, "a")
        cis.record_strategy_usage(context, "b")
        cis.record_strategy_usage(context, "b")

        repeated = cis.get_repeated_strategies(context)
        assert "a" in repeated
        assert "b" not in repeated

    def test_record_strategy_usage_history_limit(self):
        """策略历史不超过限制"""
        cis = CognitiveImmuneSystem(strategy_history_size=5)
        context = "test"
        for i in range(10):
            cis.record_strategy_usage(context, f"s{i}")

        history = cis.strategy_history[context]
        assert len(history) == 5  # deque 自动裁剪
        # 最后五个保留
        assert [r.strategy_name for r in history] == ["s5", "s6", "s7", "s8", "s9"]

    def test_full_immunie_flow(self):
        """完整免疫流程测试"""
        cis = get_cognitive_immune_system()
        context = "architecture_design"
        current_strategy = "phased_implementation"

        # 1. 首次推理，相似度不高，无重复
        similar = [("old_design", 0.6)]
        result = cis.full_immune_check(context, current_strategy, similar)
        assert not result.need_guard
        prompt = cis.generate_immune_prompt(result)
        assert prompt == ""

        # 记录使用
        cis.record_strategy_usage(context, current_strategy)

        # 2. 连续三次使用同一策略，触发多样性防护
        cis.record_strategy_usage(context, current_strategy)
        cis.record_strategy_usage(context, current_strategy)

        result = cis.full_immune_check(context, current_strategy, similar)
        assert result.need_guard
        assert ImmuneTriggerType.STRATEGY_DIVERSITY in result.triggers
        assert "TRIGGER_DIVERGENT_REASONING" in result.required_actions
        assert "替代方案" in result.suggestions[0]

        # 3. 高相似度问题，同时触发新颖性检测
        similar_high = [("same_question", 0.88)]
        result = cis.full_immune_check(context, current_strategy, similar_high)
        assert result.need_guard
        assert ImmuneTriggerType.NOVELTY_DETECTION in result.triggers
        assert "FORCE_FRESH_ANALYSIS" in result.required_actions

        # 4. 生成提示给 LLM
        prompt = cis.generate_immune_prompt(result)
        assert "新颖性检测" in prompt
        assert "策略多样性" in prompt
        assert "必须重新分析" in prompt

    def test_reset(self):
        """重置免疫系统"""
        cis = CognitiveImmuneSystem()
        context = "test"
        cis.record_strategy_usage(context, "strategy")
        cis.should_inject_doubt()  # 增加计数

        assert len(cis.strategy_history) > 0
        assert cis.decision_count > 0

        cis.reset()

        assert len(cis.strategy_history) == 0
        assert cis.decision_count == 0
