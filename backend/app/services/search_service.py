"""
ClawMind v2 - Hybrid Search Service with Multi-Factor Ranking
Architecture:
- Vector search (semantic similarity)
- Graph search (entity-based traversal)
- Multi-factor ranking: 0.6*similarity + 0.3*popularity + 0.1*rerank_score
- User feedback learning for self-improvement
- Caching: popular search results cached for 5 minutes to reduce DB hits
"""
import logging
import time
from typing import List, Dict, Any, Optional, Tuple
from app.services.neo4j_service import Neo4jService
from app.services.ollama_embedding import OllamaEmbeddingService
from app.core.config import settings

logger = logging.getLogger(__name__)


class SearchService:
    """
    Hybrid search with self-improvement via user feedback
    - **Vector search**: Semantic similarity with vector embedding
    - **Graph search**: Entity-based traversal (find memories mentioning specific entities)
    - **Multi-factor ranking**: Final score = 0.6*similarity + 0.3*popularity + 0.1*rerank_score
    - **Feedback learning**: Update popularity based on user feedback
    - **Neural Rerank**: Optional learned reranking (placeholder for future expansion)
    """
    
    def __init__(self, neo4j_service: Neo4jService, embedding_service: OllamaEmbeddingService):
        self.neo4j = neo4j_service
        self.embedding = embedding_service
        self._initialized = False
        
        # Ranking weights (as per architecture design)
        self.weights = {
            "similarity": 0.6,
            "popularity": 0.3,
            "rerank": 0.1
        }
        
        # Result cache for popular queries: (query_key) → (results, timestamp)
        # Reduces repeated database queries for the same search
        self._cache: Dict[str, Tuple[Dict, float]] = {}
        self._cache_ttl = 300  # Cache TTL: 5 minutes (seconds)
        self._max_cache_size = 100  # Max cached queries
        
    def initialize(self):
        """Initialize the search service"""
        self._initialized = True
        logger.info("✅ SearchService initialized with hybrid search + multi-factor ranking")
        logger.info(f"   Ranking weights: similarity={self.weights['similarity']}, popularity={self.weights['popularity']}, rerank={self.weights['rerank']}")
        logger.info(f"   Caching enabled: TTL={self._cache_ttl}s, max_size={self._max_cache_size}")
    
    def _clean_cache(self):
        """Remove expired entries from cache"""
        if len(self._cache) <= self._max_cache_size:
            return
            
        # Remove expired entries
        now = time.time()
        expired = [k for k, (_, ts) in self._cache.items() if now - ts > self._cache_ttl]
        for k in expired:
            del self._cache[k]
            
        # If still over max, remove oldest entries
        if len(self._cache) > self._max_cache_size:
            # Sort by timestamp (oldest first)
            sorted_items = sorted(self._cache.items(), key=lambda x: x[1][1])
            to_remove = len(sorted_items) - self._max_cache_size
            for k, _ in sorted_items[:to_remove]:
                del self._cache[k]
    
    def _get_cache_key(self, query: str, mode: str, user_id: Optional[str], limit: int) -> str:
        """Generate a cache key from query parameters"""
        return f"{mode}:{user_id or 'any'}:{limit}:{query}"
        
    def _calculate_final_score(
        self,
        similarity: float,
        popularity: int,
        rerank_score: float = 0.0
    ) -> float:
        """
        Calculate final score using multi-factor ranking formula:
        final_score = (similarity × w_similarity) + (popularity × w_popularity / (1 + popularity)) + (rerank_score × w_rerank)
        
        Normalization: popularity is normalized by (1 + popularity) to prevent it from dominating
        """
        w_sim = self.weights["similarity"]
        w_pop = self.weights["popularity"]
        w_rerank = self.weights["rerank"]
        
        # Normalize popularity to [0, 1] range
        norm_popularity = popularity / (1 + popularity)
        
        final_score = (
            similarity * w_sim +
            norm_popularity * w_pop +
            rerank_score * w_rerank
        )
        
        return final_score

    async def semantic_search(
        self,
        query: str,
        user_id: Optional[str] = None,
        limit: int = 10
    ) -> Dict[str, Any]:
        """
        Pure semantic vector search with multi-factor ranking
        Cached for 5 minutes to reduce DB queries
        """
        # Check cache first
        cache_key = self._get_cache_key(query, "semantic", user_id, limit)
        now = time.time()
        
        if cache_key in self._cache:
            cached_result, cached_ts = self._cache[cache_key]
            if now - cached_ts < self._cache_ttl:
                logger.debug(f"✅ Cache hit for semantic query: {query[:50]}...")
                cached_result["cached"] = True
                return cached_result
        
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
        if user_id is not None:
            cypher = """
            CALL db.index.vector.queryNodes('memory_embedding', $limit, $embedding)
            YIELD node, score
            WHERE node.user_id = $user_id
            RETURN node.id AS id, node.type AS type, node.content AS content, 
                   node.created_at AS created_at, node.user_id AS user_id, 
                   node.source AS source, coalesce(node.popularity, 0) AS popularity, 
                   score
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
                   node.source AS source, coalesce(node.popularity, 0) AS popularity, 
                   score
            """
            params = {
                "embedding": query_embedding,
                "limit": limit
            }
            
        results_data = self.neo4j.run_query(cypher, params)
        
        results = []
        for record in results_data:
            similarity = record["score"]
            popularity = record.get("popularity", 0)
            popularity = popularity if popularity is not None else 0
            rerank_score = 0.0  # Default for now, can be updated later with neural rerank
            
            final_score = self._calculate_final_score(similarity, popularity, rerank_score)
            
            results.append({
                "id": record["id"],
                "type": record["type"],
                "content": record["content"],
                "similarity": similarity,
                "popularity": popularity,
                "rerank_score": rerank_score,
                "final_score": final_score,
                "search_mode": "semantic",
                "metadata": {
                    "created_at": record.get("created_at"),
                    "user_id": record.get("user_id"),
                    "source": record.get("source")
                }
            })
            
        # Sort by final score
        results.sort(key=lambda x: x["final_score"], reverse=True)
            
        result = {
            "query": query,
            "results": results[:limit],
            "search_mode": "semantic",
            "total": len(results),
            "ranking_weights": self.weights,
            "cached": False
        }
        
        # Cache the result
        self._cache[cache_key] = (result, now)
        self._clean_cache()
        
        return result

    async def graph_search_by_entity(
        self,
        entity_name: str,
        user_id: Optional[str] = None,
        limit: int = 10
    ) -> Dict[str, Any]:
        """
        Graph-based search: find all memories that mention a specific entity
        This is the "graph enhancement" for hybrid search
        """
        # Find all memories connected to this entity via MENTIONS relationship
        if user_id is not None:
            cypher = """
            MATCH (e:Entity {name: $entity_name})<-[:MENTIONS]-(m:Memory)
            WHERE m.user_id = $user_id
            RETURN m.id AS id, m.type AS type, m.content AS content, 
                   m.created_at AS created_at, m.user_id AS user_id, 
                   m.source AS source, coalesce(m.popularity, 0) AS popularity
            ORDER BY m.popularity DESC, m.created_at DESC
            LIMIT $limit
            """
            params = {
                "entity_name": entity_name,
                "user_id": user_id,
                "limit": limit
            }
        else:
            cypher = """
            MATCH (e:Entity {name: $entity_name})<-[:MENTIONS]-(m:Memory)
            RETURN m.id AS id, m.type AS type, m.content AS content, 
                   m.created_at AS created_at, m.user_id AS user_id, 
                   m.source AS source, coalesce(m.popularity, 0) AS popularity
            ORDER BY m.popularity DESC, m.created_at DESC
            LIMIT $limit
            """
            params = {
                "entity_name": entity_name,
                "limit": limit
            }
            
        results_data = self.neo4j.run_query(cypher, params)
        
        results = []
        for record in results_data:
            # For graph search, similarity is based on direct connection
            similarity = 0.5  # Base similarity for graph matches
            popularity = record.get("popularity", 0)
            popularity = popularity if popularity is not None else 0
            rerank_score = 0.0
            
            final_score = self._calculate_final_score(similarity, popularity, rerank_score)
            
            results.append({
                "id": record["id"],
                "type": record["type"],
                "content": record["content"],
                "similarity": similarity,
                "popularity": popularity,
                "rerank_score": rerank_score,
                "final_score": final_score,
                "search_mode": "graph",
                "matched_entity": entity_name,
                "metadata": {
                    "created_at": record.get("created_at"),
                    "user_id": record.get("user_id"),
                    "source": record.get("source")
                }
            })
            
        # Sort by final score
        results.sort(key=lambda x: x["final_score"], reverse=True)
            
        return {
            "entity": entity_name,
            "results": results,
            "search_mode": "graph",
            "total": len(results)
        }

    async def hybrid_search(
        self,
        query: str,
        extracted_entities: Optional[List[str]] = None,
        user_id: Optional[str] = None,
        limit: int = 10
    ) -> Dict[str, Any]:
        """
        Hybrid search: combine vector search + graph search
        - Vector search finds semantically similar memories
        - Graph search finds memories connected via entities
        - All results are merged and ranked with multi-factor ranking
        - Caching: popular queries served from cache to reduce DB hits
        """
        # Check cache first
        cache_key = self._get_cache_key(query, "hybrid", user_id, limit)
        now = time.time()
        
        # Check if we have a valid cached result
        if cache_key in self._cache:
            cached_result, cached_ts = self._cache[cache_key]
            if now - cached_ts < self._cache_ttl:
                logger.debug(f"✅ Cache hit for query: {query[:50]}...")
                cached_result["cached"] = True
                return cached_result
        
        all_results = []
        
        # 1. Semantic vector search
        semantic_result = await self.semantic_search(query, user_id, limit * 2)
        if "results" in semantic_result and semantic_result["results"]:
            all_results.extend(semantic_result["results"])
        
        # 2. Graph search by entities (if we have extracted entities)
        if extracted_entities and len(extracted_entities) > 0:
            for entity in extracted_entities[:3]:  # Only top 3 entities to avoid explosion
                graph_result = await self.graph_search_by_entity(entity, user_id, limit)
                if "results" in graph_result and graph_result["results"]:
                    all_results.extend(graph_result["results"])
        
        # 3. Deduplicate (by id) and re-sort by final score
        seen_ids = set()
        unique_results = []
        for result in all_results:
            if result["id"] not in seen_ids:
                seen_ids.add(result["id"])
                unique_results.append(result)
        
        # Sort by final score and take top N
        unique_results.sort(key=lambda x: x["final_score"], reverse=True)
        final_results = unique_results[:limit]
        
        # Build result
        result = {
            "query": query,
            "extracted_entities": extracted_entities or [],
            "results": final_results,
            "search_mode": "hybrid",
            "total": len(final_results),
            "ranking_weights": self.weights,
            "cached": False
        }
        
        # Cache the result
        self._cache[cache_key] = (result, now)
        self._clean_cache()  # Cleanup old entries if needed
        
        return result
        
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
