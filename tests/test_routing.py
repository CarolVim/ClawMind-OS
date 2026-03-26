"""
Routing Contract Tests
测试路由分类后能力契约是否正确生成
"""
import pytest
from app.services.query_router import QueryRouter
from app.models.query_router import RoutingRequest


def test_memory_only_contract():
    """测试：历史/记忆类查询应该禁止搜索，只允许memory"""
    router = QueryRouter()
    request = RoutingRequest(query="我们ClawMind项目进度如何？")
    result = router.route(request)
    contract = result.capability_contract
    
    # 概念性查询应该允许memory，禁止search
    assert "memory_search" in contract.allowed_tools
    assert "web_search" not in contract.allowed_tools
    assert "memory_search" in contract.required_tools
    assert "web_search" in contract.forbidden_tools


def test_search_only_contract():
    """测试：实时/新闻查询应该禁止memory，只允许搜索"""
    router = QueryRouter()
    request = RoutingRequest(query="今天AI行业新闻有哪些？")
    result = router.route(request)
    contract = result.capability_contract
    
    # 实时查询应该允许搜索，禁止memory
    assert "web_search" in contract.allowed_tools
    assert "memory_search" not in contract.allowed_tools
    assert "web_search" in contract.required_tools
    assert "memory_search" in contract.forbidden_tools
