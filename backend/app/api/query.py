"""
ClawMind v2 - Query API Routes
GET /v1/query - Knowledge retrieval
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional
import logging
from datetime import datetime

from app.models.schemas import QueryRequest, QueryResponse, QueryResult
from app.services.neo4j_service import Neo4jService
from app.core.exceptions import GraphDatabaseException

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/query", tags=["query"])


async def get_neo4j_service():
    """Dependency: Get Neo4j service"""
    from app.main import app_state
    if not hasattr(app_state, 'neo4j_service'):
        raise HTTPException(status_code=503, detail="Neo4j service not initialized")
    return app_state.neo4j_service


@router.get(
    "",
    response_model=QueryResponse,
    summary="Query knowledge graph",
    description="Search the knowledge graph using natural language query"
)
async def query_knowledge(
    q: str = Query(..., min_length=1, description="Query string"),
    mode: str = Query(default="hybrid", enum=["semantic", "graph", "hybrid"]),
    user_id: Optional[str] = Query(default=None),
    limit: int = Query(default=10, ge=1, le=100),
    neo4j_service: Neo4jService = Depends(get_neo4j_service)
):
    """Query the knowledge graph"""
    start_time = datetime.utcnow()
    
    try:
        # Simple keyword search for MVP
        # In production, this would use vector search + graph traversal
        
        results = []
        
        # Search Memories
        memory_query = """
        MATCH (m:Memory)
        WHERE m.content CONTAINS $keyword
        """
        
        if user_id:
            memory_query += " AND m.user_id = $user_id"
            
        memory_query += """
        RETURN m.id as id, m.content as content, m.created_at as created_at,
               m.user_id as user_id, m.source as source
        ORDER BY m.created_at DESC
        LIMIT $limit
        """
        
        memory_results = neo4j_service.run_query(
            memory_query,
            {
                "keyword": q,
                "user_id": user_id,
                "limit": limit
            }
        )
        
        for record in memory_results:
            results.append(QueryResult(
                id=record["id"],
                type="memory",
                content=record["content"][:200] + "..." if len(record["content"]) > 200 else record["content"],
                score=0.8,  # Placeholder
                metadata={
                    "created_at": record["created_at"],
                    "user_id": record.get("user_id"),
                    "source": record.get("source")
                }
            ))
        
        # Calculate response time
        end_time = datetime.utcnow()
        took_ms = int((end_time - start_time).total_seconds() * 1000)
        
        return QueryResponse(
            query=q,
            answer=f"Found {len(results)} relevant memories",
            results=results,
            entities=[],
            relations=[],
            took_ms=took_ms
        )
        
    except Exception as e:
        logger.error(f"Query failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


@router.post(
    "/semantic",
    response_model=QueryResponse,
    summary="Semantic search",
    description="Vector-based semantic search (placeholder for MVP)"
)
async def semantic_search(
    request: QueryRequest,
    neo4j_service: Neo4jService = Depends(get_neo4j_service)
):
    """
    Semantic search using vector similarity.
    
    For MVP: Falls back to keyword search.
    In production: Would use Neo4j vector index or separate vector DB.
    """
    # For now, delegate to regular query
    return await query_knowledge(
        q=request.q,
        mode="semantic",
        user_id=request.user_id,
        limit=request.limit,
        neo4j_service=neo4j_service
    )
