"""
ClawMind v2 - Query Routing Models
定义查询路由的数据结构和分类类型
升级：集成 Capability Contract（能力契约）→ Execution Layer v2
升级 v2: 新增 Thinking Pattern 支持 → Thinking Layer
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Literal, Any
from enum import Enum

from app.models.thinking_models import ThinkingPattern


class QueryCategory(str, Enum):
    """查询分类 - 决定路由去向"""
    REAL_TIME = "real_time"        # 实时/最新信息 需要搜索
    HISTORICAL = "historical"      # 历史/记忆信息 需要查memory
    GENERAL = "general"            # 通用问题 可以混合
    FACTUAL = "factual"           # 事实性问题 优先搜索
    CONCEPTUAL = "conceptual"      # 概念性问题 优先memory


class QueryClassification(BaseModel):
    """查询分类结果"""
    category: QueryCategory = Field(..., description="分类结果")
    confidence: float = Field(..., ge=0.0, le=1.0, description="分类置信度")
    reasoning: str = Field("", description="分类理由")
    keywords_matched: List[str] = Field(default_factory=list, description="匹配到的关键词")
    should_use_search: bool = Field(..., description="是否应该使用外部搜索")
    should_use_memory: bool = Field(..., description="是否应该使用内部记忆")


class RoutingRequest(BaseModel):
    """路由请求"""
    query: str = Field(..., min_length=1, description="用户查询")
    user_id: Optional[str] = Field(default=None, description="用户ID")


class CapabilityContract(BaseModel):
    """
    📜 Agent Capability Contract - 能力契约
    
    Defines exactly what tools an Agent is allowed to call,
    what tools MUST be called, and what tools are forbidden.
    
    This is the upgraded version of simple memory/search constraints.
    """
    task_name: str = Field(..., description="Name of the task being executed")
    allowed_tools: List[str] = Field(default_factory=list, description="Tools allowed to be called")
    required_tools: List[str] = Field(default_factory=list, description="Tools that MUST be called (enforced)")
    forbidden_tools: List[str] = Field(default_factory=list, description="Tools that are NOT allowed")
    description: Optional[str] = Field(default=None, description="Optional description")
    
    # v2 新增: 思维模式支持
    thinking_pattern: Optional[ThinkingPattern] = Field(
        default=None, 
        description="🧠 Selected thinking pattern that Agent must follow"
    )
    required_thinking_steps: List[str] = Field(
        default_factory=list, 
        description="Required thinking step names that must be executed"
    )
    
    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump()
    
    @classmethod
    def from_query_classification(cls, category: QueryClassification, task_name: str = "query_routing") -> "CapabilityContract":
        """
        Create CapabilityContract from QueryClassification automatically
        
        Legacy routing constraints upgraded to full capability contract
        """
        allowed = []
        required = []
        forbidden = []
        
        if category.should_use_search:
            allowed.append("web_search")
            required.append("web_search")  # REAL_TIME requires actual web_search execution
        else:
            forbidden.append("web_search")
        
        if category.should_use_memory:
            allowed.append("memory_search")
            required.append("memory_search")  # HISTORICAL requires actual memory_search
        else:
            forbidden.append("memory_search")
            forbidden.append("memory_write")
        
        # Always require the final answer tool
        required.append("finish_task")
        
        return cls(
            task_name=task_name,
            allowed_tools=allowed,
            required_tools=required,
            forbidden_tools=forbidden,
            description=f"Auto-generated from query classification: {category.category.value}"
        )
    
    @classmethod
    def from_thinking_pattern(
        cls, 
        pattern: ThinkingPattern, 
        task_name: str = "structured_thinking"
    ) -> "CapabilityContract":
        """
        Create CapabilityContract from a Thinking Pattern
        
        This automatically adds required steps to required_tools
        and enforces execution order via ThinkingGuard
        """
        allowed = []
        required = []
        forbidden = []
        
        # Add all thinking steps as required "tools" (each step is a tool execution)
        for step in pattern.get_required_steps():
            required.append(f"thinking_step:{step.name}")
        
        # Always require finish_task at the end
        required.append("finish_task")
        
        return cls(
            task_name=task_name,
            allowed_tools=allowed,
            required_tools=required,
            forbidden_tools=forbidden,
            thinking_pattern=pattern,
            required_thinking_steps=[step.name for step in pattern.get_required_steps()],
            description=f"Thinking pattern: {pattern.name} ({pattern.category})"
        )


class RoutingResponse(BaseModel):
    """路由响应"""
    query: str = Field(..., description="原始查询")
    classification: QueryClassification = Field(..., description="分类结果")
    recommended_source: Literal["search", "memory", "both"] = Field(
        ..., description="推荐数据源"
    )
    constraints: Dict[str, bool] = Field(default_factory=dict, description="执行约束")
    """
    约束说明：
    - memory_forbidden: true → 禁止使用memory
    - search_forbidden: true → 禁止使用search
    """
    capability_contract: Optional[CapabilityContract] = Field(
        default=None, 
        description="📜 New: Full capability contract for ExecutionGuard"
    )