"""
ClawMind v2 - Routing Validator Service
路由验证服务 - 强制执行数据源约束
v2 升级: 现在使用 ExecutionGuard + CapabilityContract 进行更强的验证

作用：
当Agent/LLM决定使用的数据源和路由推荐不一致时，
这个服务可以进行拦截和纠正，保证不会误用。

v2 变化：
- 保持向后兼容，原有API不变
- 底层升级为完整的 ExecutionGuard 能力契约验证
"""
import logging
from typing import Tuple, Optional, Dict, List

from app.models.query_router import RoutingResponse, QueryCategory, CapabilityContract
from app.services.query_router import QueryRouter, get_query_router
from app.services.execution_guard import (
    ExecutionGuard,
    CapabilityValidator,
    get_execution_guard
)

logger = logging.getLogger(__name__)


class RoutingValidator:
    """路由验证器 - 强制执行数据源约束
    
    ⭐ v2 升级：底层使用 ExecutionGuard 进行完整的能力契约验证
    同时保持原有API向后兼容
    """
    
    def __init__(self, router: QueryRouter = None):
        self.router = router or get_query_router()
        self.execution_guard = get_execution_guard()
    
    def validate(
        self,
        query: str,
        used_memory: bool,
        used_search: bool
    ) -> Tuple[bool, str]:
        """
        验证是否符合路由约束
        
        v2 升级：现在这个方法只是兼容性入口，
        完整验证请使用 capability_contract + execution_guard
        
        Args:
            query: 用户查询
            used_memory: 是否实际使用了memory
            used_search: 是否实际使用了search
            
        Returns:
            (is_valid, message)
            is_valid=False → 违规，应该拦截
        """
        routing = self.router.route(RoutingRequest(query=query))
        constraints = routing.constraints
        
        if constraints.get("memory_forbidden") and used_memory:
            msg = (
                f"❌ 路由违规: 查询『{query}』被分类为{str(routing.classification.category.value)}，"
                f"禁止使用内部记忆，但仍然使用了memory。"
            )
            logger.warning(msg)
            return False, msg
        
        if constraints.get("search_forbidden") and used_search:
            msg = (
                f"❌ 路由违规: 查询『{query}』被分类为{str(routing.classification.category.value)}，"
                f"禁止使用外部搜索，但仍然使用了search。"
            )
            logger.warning(msg)
            return False, msg
        
        return True, "✅ 验证通过"
    
    def get_capability_contract(self, query: str) -> CapabilityContract:
        """
        v2 新增: 获取完整的能力契约
        
        Args:
            query: 用户查询
            
        Returns:
            CapabilityContract 能力契约，可直接给 ExecutionGuard 使用
        """
        routing = self.router.route(RoutingRequest(query=query))
        return routing.capability_contract
    
    def validate_with_contract(
        self,
        contract: CapabilityContract,
        executed_tools: List[str],
        executed_call_ids: Dict[str, str]
    ) -> None:
        """
        v2 新增: 使用能力契约进行完整验证
        
        Args:
            contract: 能力契约
            executed_tools: 实际执行的工具列表
            executed_call_ids: Dict[tool_name, tool_call_id]
            
        Raises:
            FakeExecutionError: 伪执行检测失败
            CapabilityViolationError: 能力契约违规
        """
        self.execution_guard.guard(contract, executed_tools, executed_call_ids)
    
    def get_recommended_sources(self, query: str) -> Tuple[bool, bool]:
        """
        获取推荐的数据源使用方式
        
        Returns:
            (should_use_search, should_use_memory)
        """
        classification = self.router.classify(query)
        return classification.should_use_search, classification.should_use_memory
    
    def should_block_memory(self, query: str) -> bool:
        """判断是否应该block memory访问"""
        classification = self.router.classify(query)
        return not classification.should_use_memory
    
    def should_block_search(self, query: str) -> bool:
        """判断是否应该block search访问"""
        classification = self.router.classify(query)
        return not classification.should_use_search
    
    def explain(self, query: str) -> str:
        """生成人类可读的路由解释"""
        routing = self.router.route(RoutingRequest(query=query))
        cls = routing.classification
        
        lines = [
            f"查询: {query}",
            f"分类: {cls.category.value}",
            f"置信度: {cls.confidence:.2f}",
            f"推荐数据源: {routing.recommended_source}",
            f"约束: memory={'❌禁止' if routing.constraints.get('memory_forbidden') else '✅允许'}, "
                  f"search={'❌禁止' if routing.constraints.get('search_forbidden') else '✅允许'}",
        ]
        
        if routing.capability_contract:
            contract = routing.capability_contract
            lines.append(f"能力契约: required=[{', '.join(contract.required_tools)}]")
            lines.append(f"  forbidden=[{', '.join(contract.forbidden_tools)}]")
        
        if cls.keywords_matched:
            lines.append(f"匹配关键词: {', '.join(cls.keywords_matched)}")
        
        lines.append(f"推理: {cls.reasoning}")
        
        return "\n".join(lines)


# 全局单例
_validator_instance: Optional[RoutingValidator] = None


def get_routing_validator() -> RoutingValidator:
    """获取RoutingValidator单例"""
    global _validator_instance
    if _validator_instance is None:
        _validator_instance = RoutingValidator()
        logger.info("RoutingValidator initialized (v2 with ExecutionGuard)")
    return _validator_instance
