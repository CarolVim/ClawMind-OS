"""
ClawMind v2 - Query Routing API Endpoints
查询路由API端点 - 对外提供查询分类和路由决策服务
"""
from fastapi import APIRouter, Depends, HTTPException, Query
import logging
from datetime import datetime

from app.models.query_router import (
    RoutingRequest,
    RoutingResponse,
    QueryClassification
)
from app.services.query_router import QueryRouter, get_query_router

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/route", tags=["query-routing"])


@router.post(
    "",
    response_model=RoutingResponse,
    summary="Route a query to the appropriate data source",
    description="""
    对用户查询进行分类，决定应该使用哪个数据源：
    - real_time → search ONLY (禁止使用memory)
    - historical → memory ONLY (禁止使用search)
    - factual → search优先
    - conceptual → memory优先
    - general → both
    
    返回包含执行约束，调用方必须遵守约束！
    """
)
async def route_query(
    request: RoutingRequest,
    router: QueryRouter = Depends(get_query_router),
):
    """对查询进行路由，返回推荐数据源和执行约束"""
    start_time = datetime.utcnow()
    
    try:
        response = router.route(request)
        
        end_time = datetime.utcnow()
        took_ms = int((end_time - start_time).total_seconds() * 1000)
        
        logger.info(
            f"Query routed: '{request.query}' → "
            f"{response.recommended_source} "
            f"(confidence={response.classification.confidence:.2f}) "
            f"in {took_ms}ms"
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Query routing failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Routing failed: {e}")


@router.post(
    "/classify",
    response_model=QueryClassification,
    summary="Just classify the query without full routing",
    description="只进行分类，返回分类结果"
)
async def classify_query(
    request: RoutingRequest,
    router: QueryRouter = Depends(get_query_router),
):
    """仅分类，返回分类结果"""
    return router.classify(request.query)


@router.get(
    "/health",
    summary="Check if query router is healthy",
    description="健康检查"
)
async def router_health(
    router: QueryRouter = Depends(get_query_router),
):
    """检查路由服务是否正常"""
    # 做一个简单测试
    test_query = "最新的OpenClaw更新是什么"
    classification = router.classify(test_query)
    
    return {
        "status": "healthy",
        "service": "query-router",
        "test_passed": classification.category == "real_time",
        "test_result": classification.dict()
    }
