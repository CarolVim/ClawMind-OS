"""
ClawMind v2 - Query API Routes
"""
from fastapi import APIRouter, Depends, Query, HTTPException
from typing import Optional
import logging
from datetime import datetime
from neo4j import GraphDatabase

from app.models.schemas import QueryRequest, QueryResponse, QueryResult
from app.services.neo4j_service import Neo4jService
from app.services.ollama_embedding import OllamaEmbeddingService
from app.services.search_service import SearchService
from app.core.exceptions import GraphDatabaseException
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/query", tags=["query"])

# Global service instances (lazy initialized)
_embedding_service = None
_neo4j_service = None
_search_service = None


def _get_neo4j_service() -> Neo4jService:
    global _neo4j_service
    if _neo4j_service is None:
        _neo4j_service = Neo4jService()
        # Neo4j doesn't need async init - synchronous initialize works here
        _neo4j_service._driver = GraphDatabase.driver(
            settings.NEO4J_URI,
            auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
        )
        _neo4j_service._driver.verify_connectivity()
        _neo4j_service._initialized = True
        logger.info("Neo4jService initialized")
    return _neo4j_service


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


from app.services.neo4j_service import Neo4jService

def _get_search_service(
    neo4j_service: Neo4jService = Depends(_get_neo4j_service),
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
    q: str = Query(..., description="Query string (empty for all results)"),
    mode: str = Query("hybrid", description="Search mode", enum=["semantic", "graph", "hybrid"]),
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    limit: int = Query(10, description="Max number of results to return", ge=1, le=100),
    search_service: SearchService = Depends(_get_search_service),
):
    """Query the knowledge graph"""
    start_time = datetime.utcnow()

    try:
        # Simple keyword search for MVP
        # In production, this would use vector search + graph traversal
        results = []

        # Split query into keywords and match all
        # All keywords must be present (case-insensitive)
        # Also handle Chinese words that are written together without spaces
        from typing import List
        import re

        # First split by spaces
        space_tokens = [w.strip() for w in q.split() if len(w.strip()) > 0]

        # For each token, if it contains Chinese characters, split into individual characters/words
        # Simple approach: extract all Chinese character sequences and split into 2-gram chunks
        keywords: List[str] = []
        for token in space_tokens:
            # Find all Chinese character sequences
            chinese_sequences = re.findall(r'[\u4e00-\u9fff]+', token)
            if chinese_sequences:
                for seq in chinese_sequences:
                    # Add the full sequence
                    keywords.append(seq)
                    # Add 2-gram chunks for partial matching
                    if len(seq) >= 2:
                        for i in range(len(seq) - 1):
                            keywords.append(seq[i:i+2])
            # Add non-Chinese tokens as-is
            non_chinese = re.sub(r'[\u4e00-\u9fff]+', '', token)
            if len(non_chinese.strip()) > 0:
                keywords.append(non_chinese.strip())

        # Remove duplicates and empty
        keywords = list(set([k.lower() for k in keywords if len(k) > 0]))

        # Build query with multiple keyword conditions
        conditions = []
        params = {}
        for i, keyword in enumerate(keywords):
            conditions.append(f"toLower(m.content) CONTAINS toLower($kw{i})")
            params[f"kw{i}"] = keyword

        if user_id:
            conditions.append("m.user_id = $user_id")

        params["limit"] = limit
        params["user_id"] = user_id

        # Build WHERE clause - handle empty conditions (return all results)
        whereClause = ""
        if len(conditions) > 0:
            whereClause = "WHERE\n  " + "\n  AND\n  ".join(conditions)

        memory_query = f"""
        MATCH (m:Memory)
        {whereClause}
        RETURN m.id AS id, m.content AS content, m.created_at AS created_at,
               m.user_id AS user_id, m.source AS source
        ORDER BY m.created_at DESC
        LIMIT $limit
        """

        # For now, use keyword search regardless of mode
        # Full semantic vector search is implemented in search_service.semantic_search()
        # TODO: Integrate vector search properly here

        # Get neo4j directly from search_service constructor
        neo4j = search_service.neo4j
        if not neo4j._initialized:
            neo4j.initialize()

        memory_results = neo4j.run_query(
            memory_query,
            params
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


# Statistics response model
from pydantic import BaseModel

class StatsResponse(BaseModel):
    total_memories: int
    total_entities: int
    total_relations: int

@router.get(
    "/stats",
    response_model=StatsResponse,
    summary="Get overall database statistics",
    description="Count total nodes and relations for dashboard"
)
async def get_stats(
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    neo4j_service: Neo4jService = Depends(_get_neo4j_service),
):
    """Get overall database statistics for dashboard"""
    try:
        # Build query with optional user filter
        where_clause = ""
        params = {}
        if user_id:
            where_clause = "WHERE m.user_id = $user_id"
            params["user_id"] = user_id
        
        # Count all three types
        query = f"""
        MATCH (m:Memory) {where_clause}
        RETURN count(m) as total_memories
        """
        result = neo4j_service.run_query(query, params)
        total_memories = result[0]["total_memories"]
        
        # Count entities
        query = "MATCH (e:Entity) RETURN count(e) as total_entities"
        result = neo4j_service.run_query(query, {})
        total_entities = result[0]["total_entities"]
        
        # Count relationships
        query = "MATCH ()-[r]->() RETURN count(r) as total_relations"
        result = neo4j_service.run_query(query, {})
        total_relations = result[0]["total_relations"]
        
        return StatsResponse(
            total_memories=total_memories,
            total_entities=total_entities,
            total_relations=total_relations
        )
        
    except Exception as e:
        logger.error(f"Failed to get stats: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {e}")
