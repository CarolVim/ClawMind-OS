"""
ClawMind v2 - API Routes
Main API endpoints with performance tracking
"""
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, status

from app.services.ingest_service import IngestService
from app.services.query_service import QueryService
from app.services.neo4j_service import Neo4jService
from app.models.schemasperformance_tracker import RequestPerformance, StepPerformance
from app.models.schemas import (
    HealthResponse,
    ComponentHealth,
    IngestRequest,
    IngestResponse,
    QueryRequest,
    QueryResponse,
    ProcessingStatus
)
from app.core.exceptions import ValidationException

logger = logging.getLogger(__name__)

# API Router
router = APIRouter(prefix="/api")


# Dependency: Get Neo4j Service
async def get_neo4j_service() -> Neo4jService:
    """Dependency: Get Neo4j service instance"""
    # Create singleton instance
    neo4j_service = Neo4jService()
    await neo4j_service.initialize()
    return neo4j_service


# Dependency: Get Ingest Service
async def get_ingest_service(neo4j_service: Neo4jService = Depends(get_neo4j_service)) -> IngestService:
    """Dependency: Get Ingest service instance"""
    # Check environment for LLM
    import os
    use_llm = bool(os.getenv('OPENAI_API_KEY') and not os.getenv('OPENAI_API_KEY').startswith('sk-'))
    
    return IngestService(neo4j_service=neo4j_service, use_llm=use_llm)


# Dependency: Get Query Service
async def get_query_service(neo4j_service: Neo4jService = Depends(get_neo4j_service)) -> QueryService:
    """Dependency: Get Query service instance"""
    return QueryService(neo4j_service=neo4j_service)


@router.get("/", response_model=Dict[str, Any])
async def root():
    """Root endpoint"""
    return {
        "service": "ClawMind v2",
        "version": "2.0.0",
        "status": "operational",
        "endpoints": {
            "health": "/api/health",
            "ingest": "/api/ingest",
            "query": "/api/query",
            "docs": "/docs"
        }
    }


@router.get("/health", response_model=HealthResponse)
async def health_check(neo4j_service: Neo4jService = Depends(get_neo4j_service)):
    """Health check endpoint"""
    try:
        # Check components
        neo4j_status = "healthy"
        
        # Verify Neo4j connection
        try:
            await neo4j_service.initialize()
            neo4j_status = "healthy"
            neo4j_initialized = True
        except Exception as e:
            neo4j_status = "disconnected"
            neo4j_initialized = False
        
        components = {
            "neo4j": ComponentHealth(
                status=neo4j_status,
                details={"initialized": neo4j_initialized} if neo4j_initialized else {"error": str(e)}
            )
        }
        
        return HealthResponse(
            status="healthy" if neo4j_status == "healthy" else "degraded",
            version="2.0.0",
            components=components,
            timestamp=datetime.utcnow()
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service health check failed"
        )


@router.post("/ingest", response_model=IngestResponse)
async def ingest_content(
    request: IngestRequest,
    ingest_service: IngestService = Depends(get_ingest_service)
):
    """
    Ingest content endpoint with performance tracking
    
    Args:
        request: IngestRequest containing content and metadata
        
    Returns:
        IngestResponse with status and entity information
    """
    try:
        # Start performance tracking
        perf = RequestPerformance(request_id=request.content[:50] if request.content else "unknown")
        
        # Step 1: Validation
        perf.start_step("content_validation")
        if not request.content or not request.content.strip():
            perf.complete_step("content_validation", success=False, error="Content cannot be empty")
            raise ValidationException("Content cannot be empty")
        perf.complete_step("content_validation")
        
        # Initialize services if needed
        await ingest_service.initialize()
        
        # Step 2: Processing
        perf.start_step("entity_extraction")
        try:
            result = await ingest_service.ingest(request)
        perf.complete_step("entity_extraction")
        except Exception as e:
            perf.complete_step("entity_extraction", success=False, error=str(e))
            raise
        
        # Step 3: Persistence
        perf.start_step("graph_persistence")
        try:
            # Already done in ingest_service
            perf.complete_step("graph_persistence")
        except Exception as e:
            perf.complete_step("graph_persistence", success=False, error=str(e))
            raise
        
        # Mark request as completed
        perf.complete(success=True)
        
        logger.info(f"✅ Ingest completed successfully: {perf.get_summary()}")
        
        return result
        
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        logger.error(f"❌ Ingest failed: {e}", exc_info=True)
        
        # Mark request as failed
        perf.complete(success=False, error=str(e))
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ingest failed: {str(e)}"
        )


@router.get("/query", response_model=QueryResponse)
async def query_knowledge(
    query: str,
    neo4j_service: Neo4jService = Depends(get_neo4j_service)
):
    """
    Query knowledge graph endpoint
    
    Args:
        query: Search query string
        
    Returns:
        QueryResponse with matched memories and entities
    """
    try:
        # Initialize services
        await neo4j_service.initialize()
        
        # Execute query
        query_service = QueryService(neo4j_service=neo4j_service)
        result = await query_service.query(query)
        
        logger.info(f"✅ Query completed: found {len(result.results)} results")
        
        return result
        
    except Exception as e:
        logger.error(f"❌ Query failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Query failed: {str(e)}"
        )
