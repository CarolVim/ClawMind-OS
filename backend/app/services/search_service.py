"""
ClawMind v2 - Semantic Search Service with User Feedback for Self-Improvement
Supports popularity-based re-ranking and user feedback learning
"""
import logging
from typing import List, Dict, Any, Optional
from app.services.neo4j_service import Neo4jService
from app.services.ollama_embedding import OllamaEmbeddingService
from app.core.config import settings

logger = logging.getLogger(__name__)


class SearchService:
    """
    Semantic search with self-improvement via user feedback
    - Similarity search with vector embedding
    - Re-rank with popularity score (user feedback aggregated)
    - Feedback API to update popularity when user finds it useful/useless
    """
    
    def __init__(self, neo4j_service: Neo4jService, embedding_service: OllamaEmbeddingService):
        self.neo4j = neo4j_service
        self.embedding = embedding_service
        self._initialized = False
        
    def initialize(self):
        """Initialize the search service"""
        self._initialized = True
        logger.info("✅ SearchService initialized with popularity-based re-ranking")
        
    async def semantic_search(
        self,
        query: str,
        user_id: Optional[str] = None,
        limit: int = 10
    ) -> Dict[str, Any]:
        """
        Semantic search with popularity re-ranking
        Returns sorted results: similarity_score * (1 + popularity)
        """
        # Generate query embedding
        query_embedding = await self.embedding.embed_text(query)
        if not query_embedding:
            return {
                "query": query,
                "results": [],
                "took_ms": 0,
                "error": "Failed to generate embedding"
            }
            
        # Neo4j vector similarity search
        # After vector query returns nodes directly, no need to match again
        if user_id is not None:
            cypher = """
            CALL db.index.vector.queryNodes('memory_embedding', $limit, $embedding)
            YIELD node, score
            WHERE node.user_id = $user_id
            RETURN node.id AS id, node.type AS type, node.content AS content, 
                   node.created_at AS created_at, node.user_id AS user_id, 
                   node.source AS source, node.popularity AS popularity, 
                   score
            ORDER BY score * (1 + node.popularity) DESC
            """
            params = {
                "embedding": query_embedding,
                "limit": limit,
                "user_id": user_id
            }
        else:
            cypher = """
            CALL db.index.vector.queryNodes('memory_embedding', $limit, $embedding)
            YIELD node, score
            RETURN node.id AS id, node.type AS type, node.content AS content, 
                   node.created_at AS created_at, node.user_id AS user_id, 
                   node.source AS source, node.popularity AS popularity, 
                   score
            ORDER BY score * (1 + node.popularity) DESC
            """
            params = {
                "embedding": query_embedding,
                "limit": limit
            }
            
        results_data = self.neo4j.run_query(cypher, params)
        
        results = []
        for record in results_data:
            popularity = record.get("popularity", 0)
            popularity = popularity if popularity is not None else 0
            results.append({
                "id": record["id"],
                "type": record["type"],
                "content": record["content"],
                "similarity": record["score"],
                "popularity": popularity,
                "final_score": record["score"] * (1 + popularity),
                "metadata": {
                    "created_at": record.get("created_at"),
                    "user_id": record.get("user_id"),
                    "source": record.get("source")
                }
            })
            
        return {
            "query": query,
            "results": results,
            "took_ms": 0,  # TODO: add timing
            "total": len(results)
        }
        
    async def update_feedback(
        self,
        memory_id: str,
        is_useful: bool
    ) -> Dict[str, Any]:
        """
        Update popularity based on user feedback:
        - is_useful=True → popularity += 1
        - is_useful=False → popularity -= 1
        
        This enables self-improvement: popular results get ranked higher for similar queries in the future
        """
        # Update popularity
        cypher = """
        MATCH (m:Memory)
        WHERE m.id = $memory_id
        SET m.popularity = coalesce(m.popularity, 0) + $delta
        RETURN m.popularity as new_popularity
        """
        
        delta = 1 if is_useful else -1
        
        result = self.neo4j.run_query(cypher, {
            "memory_id": memory_id,
            "delta": delta
        })
        
        new_popularity = result[0]["new_popularity"] if result else 0
        
        logger.info(f"✅ Feedback recorded: memory={memory_id} useful={is_useful} new_popularity={new_popularity}")
        
        return {
            "memory_id": memory_id,
            "is_useful": is_useful,
            "new_popularity": new_popularity
        }
        
    async def get_popularity(self, memory_id: str) -> int:
        """Get current popularity for a memory"""
        cypher = """
        MATCH (m:Memory)
        WHERE m.id = $memory_id
        RETURN coalesce(m.popularity, 0) as popularity
        """
        result = self.neo4j.run_query(cypher, {"memory_id": memory_id})
        return result[0]["popularity"] if result else 0
