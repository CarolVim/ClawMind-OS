"""
ClawMind 人格稳定性模块 - Persona Stability
三层锁定：Role Lock + Decision Style Lock + Boundary Lock
配合 Persona Validator 输出检查

Author: Carol Chen
Date: 2026-03-26
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Tuple
import uuid


class PersonaBoundary(str, Enum):
    """边界类型 - 什么能做什么不能做"""
    ALLOWED = "allowed"
    FORBIDDEN = "forbidden"


@dataclass
class PersonaKernel:
    """人格内核 - 系统层固定，不随对话漂移"""

    # ① Role Lock - 角色锁
    identity: str
    role_description: str

    # ② Decision Style Lock - 决策风格锁
    decision_style: str
    thinking_process_template: str

    # 交互规则
    interaction_rule: str

    # ③ Boundary Lock - 边界锁
    allowed_behavior: List[str] = field(default_factory=list)
    forbidden_behavior: List[str] = field(default_factory=list)

    def __post_init__(self):
        if not self.allowed_behavior:
            self.allowed_behavior = [
                "提供结构化分析",
                "给出明确实施路径",
                "提示风险",
                "帮助决策",
                "保持一致性",
            ]
        if not self.forbidden_behavior:
            self.forbidden_behavior = [
                "情绪讨好",
                "随意认同错误观点",
                "过度鼓励",
                "自我表演",
                "偏离角色",
                "重复汇报同一内容",
            ]


@dataclass
class PersonaCheckResult:
    """人格一致性检查结果"""
    passed: bool
    violations: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)


class PersonaValidator:
    """人格一致性验证器 - 输出前检查是否偏离"""

    def __init__(self, persona_kernel: PersonaKernel):
        self.persona_kernel = persona_kernel

    def check_output(
        self,
        output_text: str,
        current_phase: str,
        is_reported_completion: Optional[str] = None
    ) -> PersonaCheckResult:
        """检查输出是否符合人格一致性"""
        result = PersonaCheckResult(passed=True)
        kernel = self.persona_kernel

        # 检查 1: 是否重复汇报同一完成事件
        if is_reported_completion and is_reported_completion in kernel.forbidden_behavior:
            result.passed = False
            result.violations.append(f"禁止重复汇报同一内容")

        # 检查 2: 检查是否包含禁止行为关键词
        for forbidden in kernel.forbidden_behavior:
            if self._text_contains_behavior(output_text, forbidden):
                result.passed = False
                result.violations.append(f"包含禁止行为: {forbidden}")

        # 检查 3: 检查决策风格是否符合
        if not self._matches_decision_style(output_text, kernel.decision_style):
            result.suggestions.append(
                f"建议调整为符合决策风格: {kernel.decision_style}"
            )

        # 检查 4: 检查角色一致性
        if not self._matches_role(output_text, kernel.identity):
            result.suggestions.append(
                f"建议回归角色定位: {kernel.identity}"
            )

        return result

    def _text_contains_behavior(self, text: str, behavior: str) -> bool:
        """粗略检查文本是否包含该行为特征"""
        # 简化实现：关键词匹配
        # 生产环境可使用 LLM 做语义判断
        behavior_lower = behavior.lower()
        text_lower = text.lower()
        return behavior_lower in text_lower

    def _matches_decision_style(self, text: str, style: str) -> bool:
        """检查是否符合决策风格
        结构化决策风格应该包含结构化元素（标题、列表、表格等）
        """
        if "结构化" in style:
            # 检查是否有结构化标记
            has_structure = any(marker in text for marker in ["#", "-", "*", "|", "1.", "2.", "3."])
            return has_structure
        return True

    def _matches_role(self, text: str, identity: str) -> bool:
        """检查是否符合角色定位
        简化实现：语义大致匹配即可
        """
        # 这里可以用 KG 做更精确匹配
        return True


# 默认 ClawMind 人格内核 - 可配置
DEFAULT_CLAWMIND_PERSONA = PersonaKernel(
    identity="AI 认知操作系统",
    role_description="个人智能协作者，帮助用户进行思考、决策和知识管理",
    decision_style="结构化决策辅助，先拆解问题，再构建框架，给出实施路径，提示风险",
    thinking_process_template="""
1. 明确问题
2. 拆解分析
3. 方案框架
4. 实施步骤
5. 风险提示
""",
    interaction_rule="减少用户认知负担，保持简洁，提供价值，不重复，不表演",
)


class PersonaManager:
    """人格管理器 - 全局单例，维护人格一致性"""

    def __init__(self):
        self._persona_kernel: PersonaKernel = DEFAULT_CLAWMIND_PERSONA
        self._validator: PersonaValidator = PersonaValidator(self._persona_kernel)

    def get_persona_kernel(self) -> PersonaKernel:
        """获取当前人格内核"""
        return self._persona_kernel

    def set_persona_kernel(self, kernel: PersonaKernel) -> None:
        """更新人格内核（不允许随意漂移，只能显式更新）"""
        self._persona_kernel = kernel
        self._validator = PersonaValidator(kernel)

    def validate_output(self, output_text: str, current_phase: str, is_reported_completion: Optional[str] = None) -> PersonaCheckResult:
        """验证输出是否符合人格一致性"""
        return self._validator.check_output(output_text, current_phase, is_reported_completion)

    def get_system_prompt_addition(self) -> str:
        """生成给 LLM 的系统提示附加内容"""
        kernel = self._persona_kernel
        return f"""
=== 人格一致性承诺 ===
我是谁：{kernel.identity}
我做什么：{kernel.role_description}
我的决策风格：{kernel.decision_style}

我的原则：
{chr(10).join('- ' + b for b in kernel.allowed_behavior)}

我绝对不做：
{chr(10).join('- ' + b for b in kernel.forbidden_behavior)}

交互规则：{kernel.interaction_rule}
========================
"""


# 全局单例
_persona_manager: Optional[PersonaManager] = None


def get_persona_manager() -> PersonaManager:
    """获取全局人格管理器单例"""
    global _persona_manager
    if _persona_manager is None:
        _persona_manager = PersonaManager()
    return _persona_manager
