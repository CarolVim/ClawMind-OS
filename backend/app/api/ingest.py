"""
ClawMind v2 - Ingest API Routes
POST /v1/ingest - Main entry for content ingestion
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Request
from fastapi.responses import JSONResponse
from typing import Dict, Any, List
import logging
from datetime import datetime

from app.models.schemas import (
    IngestRequest, IngestResponse, IngestBatchRequest,
    ProcessingStatus
)
from app.services.ingest_service import IngestService
from app.services.neo4j_service import Neo4jService
from app.core.exceptions import exception_to_http_response, ValidationException

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/ingest", tags=["ingest"])


# ============= Dependencies =============

async def get_neo4j_service():
    """Dependency: Get Neo4j service instance"""
    # In production, this would be a singleton managed by the app
    from app.main import app_state
    if not hasattr(app_state, 'neo4j_service'):
        raise HTTPException(status_code=503, detail="Neo4j service not initialized")
    return app_state.neo4j_service


async def get_ingest_service(
    neo4j_service: Neo4jService = Depends(get_neo4j_service)
) -> IngestService:
    """Dependency: Get Ingest service instance"""
    # Create new instance per request (stateless)
    # Enable LLM extraction if OPENAI_API_KEY is configured
    # For OpenAI: key starts with sk-
    # For Ollama: key is "ollama" and OLLAMA_ENABLED=true
    import os
    from app.core.config import settings
    use_llm = False
    if settings.OLLAMA_ENABLED:
        # Ollama mode - always enable when OLLAMA_ENABLED is true
        # Ollama doesn't require API key locally
        use_llm = True
    else:
        # OpenAI mode - check key starts with sk-
        use_llm = bool(os.getenv('OPENAI_API_KEY') and os.getenv('OPENAI_API_KEY').startswith('sk-'))
    service = IngestService(neo4j_service=neo4j_service, use_llm=use_llm)
    await service.initialize()
    return service


# ============= Routes =============

@router.post(
    "",
    response_model=IngestResponse,
    status_code=202,
    summary="Ingest single content",
    description="""
    Ingest a single piece of content into the knowledge graph.
    
    The content will be:
    1. Validated and preprocessed
    2. Analyzed for entities and relations
    3. Stored in Neo4j graph database
    
    Returns immediately with a processing ID. Check status via GET /ingest/{id}
    """
)
async def ingest_single(
    request: IngestRequest,
    background_tasks: BackgroundTasks,
    ingest_service: IngestService = Depends(get_ingest_service)
):
    """
    Ingest a single content item.
    
    For MVP: Synchronous processing
    For production: Should use background tasks + queue
    """
    try:
        # Validate request
        if not request.content or not request.content.strip():
            raise ValidationException("Content cannot be empty or whitespace only")
        
        # For MVP: Process synchronously
        # In production, this should be queued
        result = await ingest_service.ingest(request)
        
        return result
        
    except Exception as e:
        logger.error(f"Ingest failed: {e}", exc_info=True)
        if isinstance(e, HTTPException):
            raise
        raise HTTPException(status_code=500, detail=f"Ingest failed: {str(e)}")


@router.post(
    "/batch",
    response_model=List[IngestResponse],
    status_code=202,
    summary="Ingest batch content",
    description="Ingest multiple content items in a single request. Each item is processed independently."
)
async def ingest_batch(
    request: IngestBatchRequest,
    ingest_service: IngestService = Depends(get_ingest_service)
):
    """Ingest multiple content items"""
    results = []
    
    for item in request.items:
        try:
            result = await ingest_service.ingest(item)
            results.append(result)
        except Exception as e:
            # Log error but continue processing other items
            logger.error(f"Batch item failed: {e}")
            results.append(IngestResponse(
                id=f"ing_failed_{datetime.utcnow().timestamp()}",
                status=ProcessingStatus.FAILED,
                message=f"Failed: {str(e)}",
                created_at=datetime.utcnow()
            ))
    
    return results


@router.get(
    "/{ingest_id}/status",
    response_model=IngestResponse,
    summary="Get ingest status",
    description="Check the processing status of a previously submitted ingest request."
)
async def get_ingest_status(
    ingest_id: str,
    neo4j_service: Neo4jService = Depends(get_neo4j_service)
):
    """
    Get the status of an ingest operation.
    
    For MVP: Check if Memory node exists in graph
    """
    try:
        # Query Neo4j for memory node
        result = neo4j_service.run_query(
            """
            MATCH (m:Memory {id: $memory_id})
            RETURN m.id as id, m.content as content, m.created_at as created_at
            """,
            {"memory_id": ingest_id}
        )
        
        if result:
            return IngestResponse(
                id=ingest_id,
                status=ProcessingStatus.COMPLETED,
                message="Content successfully ingested and stored in knowledge graph",
                created_at=datetime.fromisoformat(result[0].get("created_at", datetime.utcnow().isoformat()))
            )
        else:
            # Check if it's pending or failed
            return IngestResponse(
                id=ingest_id,
                status=ProcessingStatus.PENDING,
                message="Ingest request is being processed or was not found",
                created_at=datetime.utcnow()
            )
            
    except Exception as e:
        logger.error(f"Failed to get ingest status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")


@router.get(
    "/health",
    summary="Ingest service health check"
)
async def health_check(
    neo4j_service: Neo4jService = Depends(get_neo4j_service)
):
    """Quick health check for ingest service"""
    try:
        # Test Neo4j connectivity
        result = neo4j_service.run_query("RETURN 1 as test")
        return {
            "status": "healthy",
            "neo4j": "connected",
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }
