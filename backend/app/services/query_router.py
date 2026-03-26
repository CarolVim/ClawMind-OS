"""
ClawMind v2 - Query Router Service
核心查询路由服务 - 解决"数据源边界意识"问题
升级 v2: 集成 Capability Contract → ExecutionGuard 能力契约

职责：
1. 对用户查询进行分类
2. 决定应该使用哪个数据源
3. 强制执行约束：实时查询禁止使用memory
4. v2新增: 自动生成完整的 Capability Contract 给 ExecutionGuard
"""
import re
import logging
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass

from app.models.query_router import (
    QueryCategory,
    QueryClassification,
    RoutingResponse,
    RoutingRequest,
    CapabilityContract
)

logger = logging.getLogger(__name__)


# ============= 关键词规则定义 =============
# 这些关键词强烈表示需要实时/最新信息

REAL_TIME_KEYWORDS = [
    # 时间相关
    "最新", "最近", "今天", "今天的", "昨天", "这周", "这周的", "这周最新",
    "本月", "本月的", "今年", "今年的", "新闻", "更新", "最新消息",
    "最新动态", "最新进展", "最新更新", "现在", "当前", "此刻",
    # 事件相关
    "发生了什么", "最新情况", "什么情况", "现在怎么样",
    # 天气相关
    "天气", "气温", "温度", "下雨", "晴",
    # 价格相关
    "价格", "最新价格", "现价",
    # 其他实时
    "汇率", "股价", "比分", "直播",
]

# 这些关键词强烈表示需要查找历史/记忆信息

HISTORICAL_KEYWORDS = [
    "历史", "之前", "以前", "记录", "我之前说过", "我们聊过", "聊过",
    "之前说过", "上次", "上次说", "过去", "存档", "记忆", "找一下",
    "查找", "之前的", "保存的", "存储的", "我的笔记", "我的记录",
]

# 这些关键词表示事实性问题，优先搜索

FACTUAL_KEYWORDS = [
    "什么是", "谁是", "哪里", "什么时候", "怎么", "如何", "为什么",
    "请问", "告诉我", "解释", "定义", "meaning", "what is", "who is",
    "where is", "when is", "how to", "why",
]

# 这些关键词表示概念性/内部知识问题，优先记忆
# 权重翻倍，因为它们是强烈的"内部知识"信号

CONCEPTUAL_KEYWORDS = [
    # 强烈信号 - 权重加倍
    "我的", "我们的", "我", "我们", "项目", "我的项目", "我们的项目",
    "架构", "设计", "我的想法", "我们的计划", "我的笔记", "我的记录",
    # 项目相关
    "clawmind", "openclaw", "技能", "我们做了", "我做了", "我们的架构",
    "代码", "实现", "思路", "本地", "本地项目",
]


@dataclass
class KeywordMatch:
    category: QueryCategory
    matched: List[str]
    score: float


class QueryRouter:
    """查询路由器 - 基于规则+关键词匹配进行快速分类"""
    
    def __init__(self):
        self._compile_patterns()
    
    def _compile_patterns(self):
        """预编译正则表达式模式"""
        self._patterns = {
            QueryCategory.REAL_TIME: self._compile_pattern(REAL_TIME_KEYWORDS),
            QueryCategory.HISTORICAL: self._compile_pattern(HISTORICAL_KEYWORDS),
            QueryCategory.FACTUAL: self._compile_pattern(FACTUAL_KEYWORDS),
            QueryCategory.CONCEPTUAL: self._compile_pattern(CONCEPTUAL_KEYWORDS),
        }
    
    def _compile_pattern(self, keywords: List[str]) -> re.Pattern:
        """编译关键词列表为正则表达式"""
        # 对每个关键词进行转义，然后用|连接
        escaped = [re.escape(k) for k in keywords]
        pattern = f"({'|'.join(escaped)})"
        return re.compile(pattern, re.IGNORECASE)
    
    def _match_keywords(self, query: str) -> Dict[QueryCategory, List[str]]:
        """匹配关键词，返回每个分类匹配到的关键词"""
        matches: Dict[QueryCategory, List[str]] = {}
        
        for category, pattern in self._patterns.items():
            found = pattern.findall(query.lower())
            if found:
                matches[category] = found
        
        return matches
    
    def _score_categories(self, query: str, matches: Dict[QueryCategory, List[str]]) -> List[Tuple[QueryCategory, float]]:
        """给各个分类打分，返回排序后的列表"""
        scores: List[Tuple[QueryCategory, float]] = []
        
        # 基础分数
        category_weights = {
            QueryCategory.REAL_TIME: 1.0,
            QueryCategory.HISTORICAL: 1.0,
            QueryCategory.FACTUAL: 0.8,
            QueryCategory.CONCEPTUAL: 1.6,  # 双倍权重 - 因为conceptual关键词是强烈的内部知识信号
        }
        
        for category, matched in matches.items():
            # 每个匹配关键词加权重分
            weight = category_weights.get(category, 1.0)
            score = len(matched) * weight
            
            # 额外加分：如果"最新"+"openclaw"同时出现，但没有"我的/我们的"，REAL_TIME加分
            # 如果已经有"我的/我们的/项目"，conceptual已经双倍权重了，不需要再加给real_time
            if category == QueryCategory.REAL_TIME:
                has_my = "我的" in query or "我们的" in query or "我" in query or "本地" in query
                if "最新" in query and ("openclaw" in query.lower() or "clawmind" in query.lower()) and not has_my:
                    score += 2.0
            
            # 如果是conceptual并且包含"我/我的/我们/本地/项目"，再加额外分
            # 这些词是强烈的"内部知识"信号，应该压倒real_time
            if category == QueryCategory.CONCEPTUAL:
                has_my = "我的" in query or "我们的" in query or "我" in query or "我们" in query or "本地" in query
                has_project = "项目" in query
                if has_my or has_project:
                    score += 1.5
            
            scores.append((category, score))
        
        # 如果没有任何匹配，返回通用分类
        if not scores:
            scores.append((QueryCategory.GENERAL, 0.5))
        
        # 按分数降序排序
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores
    
    def classify(self, query: str) -> QueryClassification:
        """
        对查询进行分类，决定应该走哪个路由
        
        Args:
            query: 用户查询字符串
            
        Returns:
            QueryClassification 分类结果
        """
        matches = self._match_keywords(query)
        scores = self._score_categories(query, matches)
        
        # 取最高分分类
        top_category, top_score = scores[0]
        
        # 收集所有匹配到的关键词
        all_matched = []
        for matched_list in matches.values():
            all_matched.extend(matched_list)
        
        # 去重
        all_matched = list(dict.fromkeys(all_matched))
        
        # 计算置信度: 基于分数差
        if len(scores) > 1:
            second_score = scores[1][1]
            diff = top_score - second_score
            # 分数差越大，置信度越高
            confidence = min(1.0, 0.5 + diff * 0.25)
        else:
            confidence = 0.8 if top_score > 0 else 0.5
        
        # 决定是否可以使用各个数据源
        should_use_search, should_use_memory = self._get_availability(top_category)
        
        # 生成推理说明
        reasoning = self._generate_reasoning(top_category, all_matched, scores)
        
        return QueryClassification(
            category=top_category,
            confidence=confidence,
            reasoning=reasoning,
            keywords_matched=all_matched,
            should_use_search=should_use_search,
            should_use_memory=should_use_memory
        )
    
    def _get_availability(self, category: QueryCategory) -> Tuple[bool, bool]:
        """
        根据分类决定是否可以使用各个数据源
        
        Returns:
            (should_use_search, should_use_memory)
        """
        if category == QueryCategory.REAL_TIME:
            # 实时信息：只能搜索，禁止记忆
            return True, False
        elif category == QueryCategory.HISTORICAL:
            # 历史信息：只能记忆，不需要搜索
            return False, True
        elif category == QueryCategory.FACTUAL:
            # 事实性：优先搜索，可以记忆
            return True, True
        elif category == QueryCategory.CONCEPTUAL:
            # 概念性：优先记忆，可以搜索
            return False, True
        else:  # GENERAL
            # 通用：都可以用
            return True, True
    
    def _generate_reasoning(self, category: QueryCategory, matched: List[str], scores: List[Tuple[QueryCategory, float]]) -> str:
        """生成分类推理说明"""
        if matched:
            keyword_str = "、".join(matched)
            return f"匹配关键词『{keyword_str}』，分类为{category.value}"
        else:
            return f"无关键词匹配，默认分类为{category.value}"
    
    def route(self, request: RoutingRequest) -> RoutingResponse:
        """
        完整路由处理：分类并生成路由响应
        
        v2 更新:
        - 保持原有 constraints 兼容旧代码
        - 新增 capability_contract 给 ExecutionGuard 使用
        
        Args:
            request: 路由请求
            
        Returns:
            RoutingResponse 路由响应，包含推荐数据源和执行约束
        """
        classification = self.classify(request.query)
        
        # 决定推荐数据源
        if classification.should_use_search and classification.should_use_memory:
            recommended = "both"
        elif classification.should_use_search:
            recommended = "search"
        else:
            recommended = "memory"
        
        # 生成执行约束（保持兼容）
        constraints = {
            "memory_forbidden": not classification.should_use_memory,
            "search_forbidden": not classification.should_use_search,
        }
        
        # v2 新增: 自动生成能力契约
        contract = CapabilityContract.from_query_classification(
            classification,
            task_name=f"query_routing:{classification.category.value}"
        )
        
        return RoutingResponse(
            query=request.query,
            classification=classification,
            recommended_source=recommended,
            constraints=constraints,
            capability_contract=contract
        )
    
    def check_violation(self, query: str, used_memory: bool, used_search: bool) -> Tuple[bool, str]:
        """
        检查是否违反路由约束
        
        Returns:
            (is_violation, reason)
            is_violation=True 表示违反约束，应该拦截
        """
        classification = self.classify(query)
        
        if used_memory and not classification.should_use_memory:
            return True, f"查询被分类为{QueryCategory.REAL_TIME.value}(实时信息)，禁止使用内部记忆，但实际使用了memory"
        
        if used_search and not classification.should_use_search:
            return True, f"查询被分类为{QueryCategory.HISTORICAL.value}(历史信息)，禁止使用外部搜索，但实际使用了search"
        
        return False, ""


# 全局单例
_router_instance: Optional[QueryRouter] = None


def get_query_router() -> QueryRouter:
    """获取QueryRouter单例"""
    global _router_instance
    if _router_instance is None:
        _router_instance = QueryRouter()
        logger.info("QueryRouter initialized with rule-based classification")
    return _router_instance
