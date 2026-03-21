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
from app.services.ollama_embedding import OllamaEmbeddingService
from app.core.exceptions import GraphDatabaseException
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/query", tags=["query"])

# Global embedding service instance (lazy initialized)
_embedding_service = None


def get_embedding_service() -> Optional[OllamaEmbeddingService]:
    """Get or initialize embedding service for semantic search"""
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
    description="Vector-based semantic search using Ollama embeddings"
)
async def semantic_search(
    request: QueryRequest,
    neo4j_service: Neo4jService = Depends(get_neo4j_service),
    embedding_service: Optional[OllamaEmbeddingService] = Depends(get_embedding_service)
):
    """
    Semantic search using vector similarity.
    
    Uses:
    - Ollama nomic-embed-text for query embedding
    - Neo4j vector index for cosine similarity search
    - Returns semantically similar memories
    """
    start_time = datetime.utcnow()
    
    try:
        # If embedding service not available, fall back to keyword search
        if not embedding_service:
            logger.warning("Semantic search: embedding service not available, falling back to keyword")
            return await query_knowledge(
                q=request.q,
                mode="semantic",
                user_id=request.user_id,
                limit=request.limit,
                neo4j_service=neo4j_service
            )
            
        # Generate embedding for the query
        query_embedding = await embedding_service.embed_text(request.q)
        if not query_embedding:
            logger.error("Failed to generate query embedding")
            raise HTTPException(
                status_code=503,
                detail="Failed to generate embedding for semantic search"
            )
            
        # Neo4j vector similarity search
        # Use vector index to find top-k most similar memories
        cypher_query = """
        CALL db.index.vector.queryNodes('memory_embedding', $limit, $embedding)
        YIELD node, score
        """
        
        # Add user_id filter if provided
        if request.user_id:
            cypher_query += """
            WHERE node.user_id = $user_id
            """
            
        cypher_query += """
        RETURN node.id as id, node.content as content, node.created_at as created_at,
               node.user_id as user_id, node.source as source, score
        ORDER BY score DESC
        """
        
        params = {
            "embedding": query_embedding,
            "limit": request.limit or 10,
            "user_id": request.user_id
        }
        
        results_data = neo4j_service.run_query(cypher_query, params)
        
        # Convert to QueryResult objects
        results = []
        for record in results_data:
            content = record["content"]
            # Truncate long content for response
            if len(content) > 200:
                content = content[:200] + "..."
                
            results.append(QueryResult(
                id=record["id"],
                type="memory",
                content=content,
                score=float(record["score"]),
                metadata={
                    "created_at": record.get("created_at"),
                    "user_id": record.get("user_id"),
                    "source": record.get("source"),
                    "similarity": float(record["score"])
                }
            ))
            
        # Calculate response time
        end_time = datetime.utcnow()
        took_ms = int((end_time - start_time).total_seconds() * 1000)
        
        logger.info(f"Semantic search completed: found {len(results)} results in {took_ms}ms")
        
        return QueryResponse(
            query=request.q,
            answer=f"Found {len(results)} semantically similar memories",
            results=results,
            entities=[],
            relations=[],
            took_ms=took_ms
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Semantic search failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Semantic search failed: {str(e)}")
