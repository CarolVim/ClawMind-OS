"""
ClawMind v2 - Thinking Step Guard
🛡️ 思维步骤执行检查 - 防止跳步思考

Integrated with:
- ExecutionProofSystem (已完成)
- CapabilityContract (已完成)
- Routing (已升级)

工作流程：
1. QueryRouter 选中思维模式
2. CapabilityContract 包含必需步骤
3. Agent 执行每个步骤 → OpenClaw Hook 记录证据
4. ThinkingGuard 检查：所有必需步骤都执行了吗？
5. 漏步骤 → 拦截 ❌
   全执行 → 通过 ✅
"""
import logging
from typing import Tuple, List, Optional, Dict

from app.models.thinking_models import ThinkingPattern, ThinkingStep
# Keep import here for type hints
from app.models.query_router import CapabilityContract

logger = logging.getLogger(__name__)


class ThinkingStepGuard:
    """
    🛡️ 思维步骤执行检查器
    
    防止 Agent 跳步思考，必须按照思维模式的步骤一步步执行
    """
    
    def __init__(self, eps: "ExecutionProofSystem" = None):
        # Delay import to avoid circular dependency
        from app.services.execution_guard import ExecutionProofSystem, CapabilityViolationError, get_eps
        self.eps = eps or get_eps()
        logger.info("[ThinkingGuard] initialized")
    
    def check(
        self,
        pattern: ThinkingPattern,
        executed_step_ids: Dict[str, str],  # Dict[step_name, tool_call_id]
    ) -> Tuple[bool, str]:
        """
        检查思维步骤执行情况
        
        Args:
            pattern: 思维模式
            executed_step_ids: 实际执行过的步骤，key=步骤名称，value=tool_call_id
            
        Returns:
            (is_valid, message)
            is_valid=False → 违规，应该拦截
        """
        # Delay import to avoid circular dependency
        from app.services.execution_guard import ExecutionProofSystem, CapabilityViolationError
        
        required_steps = pattern.get_required_steps()
        
        # 检查所有必需步骤都执行了
        for step in required_steps:
            if step.name not in executed_step_ids:
                msg = (
                    f"❌ 思维跳步: 思维模式 '{pattern.name}' "
                    f"必需步骤 '{step.name}' 没有执行。"
                    f"必须按照步骤顺序执行，不能跳过。"
                )
                logger.warning(msg)
                return False, msg
            
            # 检查这个步骤确实有执行证据
            # executed_step_ids[step.name] = tool_call_id
            tool_call_id = executed_step_ids[step.name]
            if not self.eps.has_evidence(tool_call_id):
                tool_name = f"thinking_step:{step.name}"
                msg = (
                    f"❌ 伪执行: 思维步骤 '{tool_name}' "
                    f"被声称执行了，但没有找到执行证据 (call_id={tool_call_id})。"
                )
                logger.warning(msg)
                return False, msg
        
        # 检查步骤顺序（可选）
        # 如果需要严格顺序，这里可以检查 executed_step_ids 的顺序是否匹配 pattern.steps
        
        logger.info(
            f"[ThinkingGuard] Check passed for pattern '{pattern.name}': "
            f"{len(required_steps)} required steps all executed"
        )
        return True, "✅ 所有必需思维步骤都已正确执行"
    
    def verify_with_contract(
        self,
        contract: CapabilityContract,
        executed_step_ids: Dict[str, str],
    ) -> None:
        """
        验证能力契约中的思维步骤要求
        如果违规，抛出 CapabilityViolationError
        """
        # Delay import to avoid circular dependency
        from app.services.execution_guard import ExecutionProofSystem, CapabilityViolationError
        
        if not contract.thinking_pattern:
            # 没有思维模式要求，直接通过
            return
        
        pattern = contract.thinking_pattern
        valid, msg = self.check(pattern, executed_step_ids)
        
        if not valid:
            raise CapabilityViolationError(msg, {
                "pattern_name": pattern.name,
                "missing_step": msg
            })


class ThinkingPatternService:
    """
    📚 思维模式服务 - 管理存储和匹配思维模式
    """
    
    def __init__(self):
        self._patterns: Dict[str, ThinkingPattern] = {}
        self._load_builtins()
    
    def _load_builtins(self) -> None:
        """加载系统内置思维模式"""
        from app.models.thinking_models import get_builtin_patterns
        builtins = get_builtin_patterns()
        for pattern in builtins:
            self.add_pattern(pattern)
        logger.info(f"[ThinkingPatternService] Loaded {len(builtins)} built-in patterns")
    
    def add_pattern(self, pattern: ThinkingPattern) -> None:
        """添加思维模式"""
        self._patterns[pattern.name] = pattern
        logger.info(f"[ThinkingPatternService] Added pattern: {pattern.name}")
    
    def get_pattern(self, name: str) -> Optional[ThinkingPattern]:
        """按名称获取思维模式"""
        return self._patterns.get(name)
    
    def list_patterns(self) -> List[ThinkingPattern]:
        """列出所有思维模式"""
        return list(self._patterns.values())
    
    def list_by_category(self, category: str) -> List[ThinkingPattern]:
        """按分类列出思维模式"""
        return [p for p in self._patterns.values() if p.category == category]
    
    def match_pattern_by_query(self, query: str) -> List[Tuple[ThinkingPattern, float]]:
        """
        根据查询文本匹配推荐思维模式
        简单关键词匹配，可以后续升级为LLM分类
        """
        results: List[Tuple[ThinkingPattern, float]] = []
        
        query_lower = query.lower()
        
        for pattern in self._patterns.values():
            score = 0.0
            
            # 分类匹配
            if pattern.category in query_lower:
                score += 0.5
            
            # 名称关键词匹配
            name_words = pattern.name.lower().split()
            for word in name_words:
                if word in query_lower:
                    score += 0.3
            
            # 描述匹配
            if pattern.description.lower() in query_lower:
                score += 0.2
            
            if score > 0:
                results.append((pattern, score))
        
        # 按分数降序
        results.sort(key=lambda x: x[1], reverse=True)
        return results


# 全局单例
_guard_instance: Optional[ThinkingStepGuard] = None
_pattern_service_instance: Optional[ThinkingPatternService] = None


def get_thinking_guard() -> ThinkingStepGuard:
    """获取全局 ThinkingStepGuard 单例"""
    global _guard_instance
    if _guard_instance is None:
        _guard_instance = ThinkingStepGuard()
    return _guard_instance


def get_pattern_service() -> ThinkingPatternService:
    """获取全局 ThinkingPatternService 单例"""
    global _pattern_service_instance
    if _pattern_service_instance is None:
        _pattern_service_instance = ThinkingPatternService()
    return _pattern_service_instance
