"""
ClawMind v2 - Extraction API Routes
With Task Router + Two-Stage Extraction + Fallback + Tool-Driven Termination
"""
from fastapi import APIRouter, Depends, Body, HTTPException
from typing import Optional, List, Dict, Any
import logging
from datetime import datetime

from app.models.schemas import ExtractionRequest, ExtractionResponse
from app.services.two_stage_extractor import TwoStageEntityExtractor
from app.services.task_router import TaskRouter
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["extraction"])

# Global service instances (lazy initialized)
_router = None
_extractor = None


def get_router() -> TaskRouter:
    global _router
    if _router is None:
        _router = TaskRouter()
        logger.info("TaskRouter initialized")
    return _router


def get_extractor() -> TwoStageEntityExtractor:
    global _extractor
    if _extractor is None:
        _extractor = TwoStageEntityExtractor()
        _extractor.initialize()
        logger.info(f"TwoStageEntityExtractor initialized (small={settings.OLLAMA_MODEL}, big={settings.OPENAI_MODEL})")
    return _extractor


@router.post(
    "/extract",
    response_model=ExtractionResponse,
    summary="Extract entities and relations with automatic routing",
    description="""
    Automatically route task to appropriate model:
    - Simple short queries → small local model (fast, cheap)
    - Complex knowledge-heavy queries → big cloud model (more capable)
    - Default → small with fallback (small first, big if fails)
    
    Follows Tool-Driven Termination architecture:
    - After extraction completes, system forces termination
    - Prevents infinite loops even when model doesn't follow prompt
    """,
)
async def extract_entities(
    request: ExtractionRequest = Body(...),
    router: TaskRouter = Depends(get_router),
    extractor: TwoStageEntityExtractor = Depends(get_extractor),
):
    """
    Extract entities and relations with automatic model routing
    """
    start_time = datetime.utcnow()
    
    try:
        # 🧭 Step 1: Router decides which model to use
        model_choice, reason = router.route(request.content)
        logger.info(f"[Router] {model_choice} - {reason}")
        
        # Step 2: Extraction with fallback
        if model_choice == "small":
            # Direct small model
            entities, relations = extractor.extract_small_only(request.content, max_retries=2)
        elif model_choice == "big":
            # Direct big model
            entities, relations = extractor.extract_big_only(request.content)
        else:
            # small_with_fallback (default)
            entities, relations = extractor.extract(request.content, max_retries=2)
        
        # Calculate timing
        end_time = datetime.utcnow()
        took_ms = int((end_time - start_time).total_seconds() * 1000)
        
        logger.info(f"[Extraction] Completed: {len(entities)} entities, {len(relations)} relations, took={took_ms}ms")
        
        # 🎯 Return with guaranteed completion (for Tool-Driven Termination)
        # Even if model didn't call finish_task, API returns complete result
        # Upper layer (OpenClaw) will force terminate
        return ExtractionResponse(
            success=True,
            model_routed_to=model_choice,
            routing_reason=reason,
           entities=entities,
            relations=relations,
            took_ms=took_ms,
            message=f"Extracted {len(entities)} entities and {len(relations)} relations",
        )
        
    except Exception as e:
        logger.error(f"[Extraction] Failed: {e}", exc_info=True)
        end_time = datetime.utcnow()
        took_ms = int((end_time - start_time).total_seconds() * 1000)
        
        # Even on error, return complete response (force termination)
        return ExtractionResponse(
            success=False,
            model_routed_to=model_choice,
            routing_reason=str(e),
            entities=[],
            relations=[],
            took_ms=took_ms,
            message=f"Extraction failed: {str(e)}",
            error=str(e)
        )


@router.get(
    "/status",
    summary="Get extraction service status",
)
async def get_status(
):
    """Get service status and configuration"""
    return {
        "status": "ready",
        "router": {
            "initialized": get_router() is not None,
            "short_text_threshold": (get_router()).short_text_threshold,
            "complex_keywords_count": len(get_router().complex_keywords),
        },
        "extractor": {
            "initialized": get_extractor() is not None,
            "small_model": settings.OLLAMA_MODEL,
            "big_model": settings.OPENAI_MODEL,
            "ollama_enabled": settings.OLLAMA_ENABLED,
        },
    }
