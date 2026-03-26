"""
测试 能量模型 - Energy Model
AI Operating System 核心调度器

Author: Carol Chen
Date: 2026-03-26
"""

import pytest
from app.services.energy_model import (
    BehaviorType,
    EnergyModel,
    EnergyState,
    ENERGY_COST,
    get_energy_model,
)


class TestEnergyModel:
    """测试能量模型"""

    def test_default_init(self):
        """默认初始化"""
        em = EnergyModel()
        assert em.remaining_energy == 100
        assert em.current_state == EnergyState.SILENCE
        assert em.activation_threshold == 0.3

    def test_activation_below_threshold(self):
        """重要性低于阈值，不激活，保持沉默"""
        em = EnergyModel(activation_threshold=0.3)
        should_activate, reason = em.check_activation(0.2)
        assert not should_activate
        assert "低于激活阈值" in reason
        assert em.should_silence()

    def test_activation_above_threshold(self):
        """重要性高于阈值，激活"""
        em = EnergyModel()
        should_activate, reason = em.check_activation(0.5)
        assert should_activate
        assert "激活成功" in reason
        assert not em.should_silence()

    def test_activation_when_depleted(self):
        """能量耗尽不激活"""
        em = EnergyModel(initial_energy=10)
        em.consume_energy(BehaviorType.MULTI_AGENT_CALL)  # 消耗 30 → 负数
        should_activate, reason = em.check_activation(0.8)
        assert not should_activate
        assert "能量耗尽" in reason

    def test_behavior_allowed_when_energy_full(self):
        """能量充足允许任何行为"""
        em = EnergyModel(initial_energy=100)
        decision = em.check_behavior_allowed(BehaviorType.DEEP_REASONING, 0.8)
        assert decision.should_activate
        assert decision.should_allow_behavior
        assert not decision.force_simplify
        assert decision.remaining_energy == 100
        assert decision.energy_cost == ENERGY_COST[BehaviorType.DEEP_REASONING]

    def test_behavior_disallowed_when_not_enough_energy(self):
        """能量不足不允许高消耗行为"""
        em = EnergyModel(initial_energy=20)
        # MULTI_AGENT_CALL 消耗 30，剩余 20 不够
        decision = em.check_behavior_allowed(BehaviorType.MULTI_AGENT_CALL, 0.8)
        assert not decision.should_allow_behavior
        assert "不足以承受" in decision.recommendation

    def test_force_simplify_when_low_energy(self):
        """低能量强制简化模式"""
        em = EnergyModel(initial_energy=100, low_energy_threshold=30)
        # 消耗 80 → 剩余 20，低于阈值
        em.consume_energy(BehaviorType.MULTI_AGENT_CALL)  # 30
        em.consume_energy(BehaviorType.DEEP_REASONING)  # 15
        em.consume_energy(BehaviorType.PLANNING)  # 15
        em.consume_energy(BehaviorType.TOOL_CALL)  # 20
        # 30+15+15+20=80 → 剩余 20

        assert em.current_state == EnergyState.LOW
        decision = em.check_behavior_allowed(BehaviorType.PLANNING, 0.5)
        assert decision.should_activate
        assert decision.should_allow_behavior
        assert decision.force_simplify  # 强制简化
        assert "简化模式" in decision.recommendation

    def test_consume_energy(self):
        """消耗能量正确"""
        em = EnergyModel(initial_energy=100)
        remaining = em.consume_energy(BehaviorType.SIMPLE_ANSWER)
        assert remaining == 100 - ENERGY_COST[BehaviorType.SIMPLE_ANSWER]
        assert em.get_total_consumed() == ENERGY_COST[BehaviorType.SIMPLE_ANSWER]

    def test_recover_energy(self):
        """恢复能量正确，不超过上限"""
        em = EnergyModel(initial_energy=100)
        em.consume_energy(BehaviorType.DEEP_REASONING)  # -15 → 85
        recovered = em.recover_energy(10)
        assert recovered == 95
        # 过量恢复不会超过初始值
        em.recover_energy(100)
        assert em.remaining_energy == 100

    def test_energy_state_transitions(self):
        """能量状态转换正确"""
        em = EnergyModel(initial_energy=100, low_energy_threshold=30)

        # 初始
        assert em.current_state == EnergyState.SILENCE

        # 激活后能量充足
        em.check_activation(0.5)
        assert em.current_state == EnergyState.FULL

        # 消耗到低能量
        for _ in range(5):
            em.consume_energy(BehaviorType.PLANNING)  # 每次 15
        # 5 * 15 = 75 → 剩余 25 < 30
        assert em.current_state == EnergyState.LOW

        # 继续消耗到耗尽
        for _ in range(2):
            em.consume_energy(BehaviorType.DEEP_REASONING)  # 15*2=30 → 总计消耗 105
        assert em.current_state == EnergyState.DEPLETED
        assert em.remaining_energy <= 0
        assert em.should_silence()

    def test_get_energy_prompt(self):
        """生成能量提示"""
        em = EnergyModel(initial_energy=100)
        decision = em.check_behavior_allowed(BehaviorType.SIMPLE_ANSWER, 0.5)
        prompt = em.get_energy_prompt(decision)
        assert "能量模型调度" in prompt
        assert f"剩余能量: {decision.remaining_energy}" in prompt

    def test_get_energy_prompt_force_simplify(self):
        """低能量提示包含简化要求"""
        em = EnergyModel(initial_energy=100, low_energy_threshold=30)
        em.consume_energy(BehaviorType.MULTI_AGENT_CALL)  # 30 → 70
        em.consume_energy(BehaviorType.MULTI_AGENT_CALL)  # 30 → 40
        em.consume_energy(BehaviorType.MULTI_AGENT_CALL)  # 30 → 10

        decision = em.check_behavior_allowed(BehaviorType.SIMPLE_ANSWER, 0.5)
        prompt = em.get_energy_prompt(decision)
        assert "强制简化模式" in prompt
        assert "简洁的回答" in prompt

    def test_behavior_statistics(self):
        """行为能量统计"""
        em = EnergyModel()
        em.consume_energy(BehaviorType.SIMPLE_ANSWER)
        em.consume_energy(BehaviorType.SIMPLE_ANSWER)
        em.consume_energy(BehaviorType.PLANNING)

        stats = em.get_behavior_statistics()
        assert stats[BehaviorType.SIMPLE_ANSWER] == 2 * ENERGY_COST[BehaviorType.SIMPLE_ANSWER]
        assert stats[BehaviorType.PLANNING] == ENERGY_COST[BehaviorType.PLANNING]

    def test_energy_cost_table_correct(self):
        """能量消耗表合理"""
        # 简单回答消耗最少
        assert ENERGY_COST[BehaviorType.SIMPLE_ANSWER] < ENERGY_COST[BehaviorType.DEEP_REASONING]
        # 深度推理 < 工具调用
        assert ENERGY_COST[BehaviorType.DEEP_REASONING] < ENERGY_COST[BehaviorType.TOOL_CALL]
        # 工具调用 < 多Agent
        assert ENERGY_COST[BehaviorType.TOOL_CALL] < ENERGY_COST[BehaviorType.MULTI_AGENT_CALL]

    def test_full_energy_flow(self):
        """完整能量流程测试"""
        em = get_energy_model()
        em.reset()

        # 1. 用户提出问题，打分重要性
        importance = 0.6  # 高重要性
        should_activate, _ = em.check_activation(importance)
        assert should_activate

        # 2. 检查是否允许规划
        plan_decision = em.check_behavior_allowed(BehaviorType.PLANNING, importance)
        assert plan_decision.should_allow_behavior
        assert not plan_decision.force_simplify
        em.consume_energy(BehaviorType.PLANNING)

        # 3. 检查是否允许工具调用
        tool_decision = em.check_behavior_allowed(BehaviorType.TOOL_CALL, importance)
        assert tool_decision.should_allow_behavior
        em.consume_energy(BehaviorType.TOOL_CALL)

        # 4. 检查是否允许深度推理
        reason_decision = em.check_behavior_allowed(BehaviorType.DEEP_REASONING, importance)
        assert reason_decision.should_allow_behavior
        em.consume_energy(BehaviorType.DEEP_REASONING)

        # 5. 生成回答（简单回答）
        answer_decision = em.check_behavior_allowed(BehaviorType.SIMPLE_ANSWER, importance)
        assert answer_decision.should_allow_behavior
        em.consume_energy(BehaviorType.SIMPLE_ANSWER)

        # 6. 获取能量提示验证
        prompt = em.get_energy_prompt(answer_decision)
        assert "能量模型调度" in prompt

        # 统计消耗
        total_consumed = em.get_total_consumed()
        expected = (
            ENERGY_COST[BehaviorType.PLANNING]
            + ENERGY_COST[BehaviorType.TOOL_CALL]
            + ENERGY_COST[BehaviorType.DEEP_REASONING]
            + ENERGY_COST[BehaviorType.SIMPLE_ANSWER]
        )
        assert total_consumed == expected

        # 7. 新用户指令恢复能量
        em.recover_energy()
        assert em.remaining_energy == 100

    def test_depleted_energy_behavior(self):
        """能量耗尽后拒绝所有行为"""
        em = EnergyModel(initial_energy=20)
        # 消耗 20 → 0
        em.consume_energy(BehaviorType.TOOL_CALL)
        assert em.remaining_energy == 0
        assert em.current_state == EnergyState.DEPLETED

        decision = em.check_behavior_allowed(BehaviorType.SIMPLE_ANSWER, 0.9)
        assert not decision.should_allow_behavior
        assert "能量耗尽" in decision.recommendation

    def test_reset(self):
        """重置能量模型"""
        em = EnergyModel(initial_energy=100)
        em.check_activation(0.5)
        em.consume_energy(BehaviorType.DEEP_REASONING)
        assert em.remaining_energy < 100

        em.reset()
        assert em.remaining_energy == 100
        assert em.current_state == EnergyState.SILENCE
        assert len(em._behavior_history) == 0

    def test_should_silence_in_silence_state(self):
        """默认沉默态应该保持沉默"""
        em = EnergyModel()
        assert em.should_silence()
