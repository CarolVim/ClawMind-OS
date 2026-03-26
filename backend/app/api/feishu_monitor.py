"""
ClawMind v2 - Feishu Monitoring API Endpoints
飞书连通性监测API端点 - 触发检查、获取报告
"""
from fastapi import APIRouter, Depends, HTTPException, Body
from typing import Optional, Dict, Any
import logging
from datetime import datetime

from app.services.neo4j_service import Neo4jService
from app.services.feishu_monitor import FeishuConnectivityMonitor
from app.core.config import settings
from app.main import app_state

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/feishu-monitor", tags=["feishu-monitor"])


# ============= Dependencies =============

async def get_neo4j_service() -> Neo4jService:
    """Dependency: Get Neo4j service instance"""
    from app.main import app_state
    if not hasattr(app_state, 'neo4j_service'):
        raise HTTPException(status_code=503, detail="Neo4j service not initialized")
    return app_state.neo4j_service


def get_monitor(
    neo4j: Neo4jService = Depends(get_neo4j_service)
) -> FeishuConnectivityMonitor:
    """Get configured monitor from environment"""
    # Get configuration from environment
    import os
    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")
    webhook_url = os.getenv("FEISHU_WEBHOOK_URL")
    
    if not app_id or not app_secret or not webhook_url:
        raise HTTPException(
            status_code=503,
            detail="Feishu configuration not found. Please set FEISHU_APP_ID, FEISHU_APP_SECRET, FEISHU_WEBHOOK_URL environment variables."
        )
    
    return FeishuConnectivityMonitor(
        app_id=app_id,
        app_secret=app_secret,
        webhook_url=webhook_url,
        neo4j=neo4j
    )


# ============= Routes =============


@router.post(
    "/check",
    summary="Run full connectivity check",
    description="Run full connectivity check: authentication + webhook + statistics + alert if needed"
)
async def full_check(
    alert_webhook: Optional[str] = Body(None, embed=True),
    fail_threshold: Optional[float] = Body(0.2, embed=True),
    monitor: FeishuConnectivityMonitor = Depends(get_monitor)
):
    """
    运行完整的连通性检查
    
    - 如果alert_webhook不提供，使用默认的FEISHU_WEBHOOK_URL
    - fail_threshold: 失败率超过这个比例就报警，默认20%
    """
    try:
        # Use default alert webhook if not provided
        if not alert_webhook:
            import os
            alert_webhook = os.getenv("FEISHU_ALERT_WEBHOOK_URL", os.getenv("FEISHU_WEBHOOK_URL", ""))
        
        result = monitor.check_and_alert(
            alert_webhook=alert_webhook,
            fail_threshold=fail_threshold
        )
        
        logger.info(f"Feishu check completed: success={result['success']}")
        return result
        
    except Exception as e:
        logger.error(f"Feishu check failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Check failed: {str(e)}")


@router.get(
    "/report",
    summary="Get daily connectivity report",
    description="Get statistics report for the last N hours"
)
async def get_report(
    hours: int = 24,
    monitor: FeishuConnectivityMonitor = Depends(get_monitor)
):
    """获取统计报告文本"""
    try:
        report_text = monitor.get_daily_report(hours=hours)
        return {
            "success": True,
            "hours": hours,
            "report": report_text,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Failed to generate report: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Report failed: {str(e)}")


@router.post(
    "/test-webhook",
    summary="Test webhook by sending a test message",
    description="Send a test message to configured webhook"
)
async def test_webhook(
    monitor: FeishuConnectivityMonitor = Depends(get_monitor)
):
    """测试webhook能否收消息"""
    try:
        success, msg = monitor.test_webhook()
        return {
            "success": success,
            "message": msg,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Webhook test failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Test failed: {str(e)}")


@router.get(
    "/health",
    summary="Health check for monitoring service",
    description="Check if monitoring service is properly configured"
)
async def health_check(
    monitor: FeishuConnectivityMonitor = Depends(get_monitor)
):
    """健康检查"""
    try:
        # Just check if we can create the monitor
        # Configuration is loaded from environment
        return {
            "status": "healthy",
            "service": "feishu-connectivity-monitor",
            "configured": True,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }
