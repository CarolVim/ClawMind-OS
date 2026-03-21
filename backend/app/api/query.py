"""
ClawMind v2 - Query API Routes
"""
from fastapi import APIRouter, Depends, Query
from typing import Optional
import logging
from datetime import datetime

from app.models.schemas import QueryRequest, QueryResponse, QueryResult
from app.services.neo4j_service import Neo4jService
from app.services.ollama_embedding import OllamaEmbeddingService
from app.services.search_service import SearchService
from app.core.exceptions import GraphDatabaseException
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/query", tags=["query"])

# Global embedding service instance (lazy initialized)
_embedding_service = None


def _get_embedding_service() -> Optional[OllamaEmbeddingService]:
    global _embedding_service
    if not settings.OLLAMA_ENABLED:
        return None
    if _embedding_service is None:
        try:
            _embedding_service = OllamaEmbeddingService()
            _embedding_service.initialize()
            logger.info("Semantic search embedding service initialized")
        except Exception as e:
            logger.warning(f"Failed to initialize embedding service: {e}")
            return None
    return _embedding_service


def _get_search_service(
    neo4j_service: Neo4jService = Depends(_get_embedding_service),
    embedding_service: Optional[OllamaEmbeddingService] = Depends(_get_embedding_service),
) -> SearchService:
    global _search_service
    if _search_service is None:
        _search_service = SearchService(neo4j_service, embedding_service)
        _search_service.initialize()
    return _search_service


@router.get(
    "",
    response_model=QueryResponse,
    summary="Query knowledge graph",
    description="Search the knowledge graph using natural language query"
)
async def query_knowledge(
    q: str = Query(..., min_length=1, description="Query string"),
    mode: str = Query(default="hybrid", enum=["semantic", "graph", "hybrid"]),
    user_id: Optional[str] = Query(default=None, description="Filter by user ID"),
    limit: int = Query(default=10, ge=1, le=100, description="Max number of results to return"),
    neo4j_service: Neo4jService = Depends(_get_search_service),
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
        RETURN m.id AS id, m.content AS content, m.created_at AS created_at,
               m.user_id AS user_id, m.source AS source
        ORDER BY m.created_at DESC
        LIMIT $limit
        """

        memory_results = neo4j_service.run_query(
            memory_query,
            {
                "keyword": q,
                "user_id": user_id,
                "limit": limit,
            }
        )

        for record in memory_results:
            results.append(QueryResult(
                id=record["id"],
                type="memory",
                content=record["content"],
                score=0.8,  # Placeholder
                metadata={
                    "created_at": record.get("created_at"),
                    "user_id": record.get("user_id"),
                    "source": record.get("source"),
                },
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
            took_ms=took_ms,
        )

    except Exception as e:
        logger.error(f"Query failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Query failed: {e}")


from fastapi import Body
from pydantic import BaseModel

class FeedbackRequest(BaseModel):
    memory_id: str
    is_useful: bool


@router.post(
    "/feedback",
    response_model=dict,
    summary="User feedback for self-improvement learning"
)
async def update_feedback(
    feedback: FeedbackRequest = Body(...),
    search_service: SearchService = Depends(_get_search_service),
):
    """
    Update popularity based on user feedback:
    - is_useful=True → popularity += 1
    - is_useful=False → popularity -= 1

    This enables self-improvement: popular results get ranked higher for similar queries in the future
    """
    result = await search_service.update_feedback(feedback.memory_id, feedback.is_useful)

    logger.info(f"✅ Feedback recorded: memory={feedback.memory_id} useful={feedback.is_useful} new_popularity={result['new_popularity']}")

    return {
        "status": "ok",
        "memory_id": feedback.memory_id,
        "is_useful": feedback.is_useful,
        "new_popularity": result["new_popularity"],
    }
