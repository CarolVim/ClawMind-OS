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


# Graph visualization response models
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

class GraphNode(BaseModel):
    id: str
    label: str
    title: Optional[str] = None
    group: Optional[str] = None
    size: Optional[int] = None
    color: Optional[str] = None

class GraphEdge(BaseModel):
    id: Optional[str] = None
    from_: str
    to: str
    label: Optional[str] = None
    arrows: Optional[str] = None

class GraphData(BaseModel):
    nodes: List[GraphNode]
    edges: List[GraphEdge]

class GraphSubgraphResponse(BaseModel):
    query: str
    graph: GraphData
    took_ms: int

# Color mapping for different entity types
_ENTITY_TYPE_COLORS = {
    "Project": "#ff6b6b",
    "Feature": "#4ecdc4",
    "Person": "#45b7d1",
    "Organization": "#96ceb4",
    "Concept": "#feca57",
    "Technology": "#ff9ff3",
    "File": "#dfe6e9",
    "Document": "#a55eea",
    "Memory": "#fd79a8",
    "Default": "#808e9b"
}

def _get_color_for_type(entity_type: str) -> str:
    """Get color for entity type"""
    return _ENTITY_TYPE_COLORS.get(entity_type, _ENTITY_TYPE_COLORS["Default"])

@router.get(
    "/graph/subgraph",
    response_model=GraphSubgraphResponse,
    summary="Get subgraph for visualization",
    description="Get related entities and relationships as nodes/edges for graph visualization"
)
async def get_subgraph(
    q: str = Query(..., description="Query keyword to find related entities"),
    depth: int = Query(2, description="Traversal depth from seed nodes", ge=1, le=5),
    limit: int = Query(100, description="Max number of nodes to return", ge=10, le=500),
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    neo4j_service: Neo4jService = Depends(_get_neo4j_service),
):
    """
    Get a subgraph for visualization:
    - Find seed entities matching keyword
    - Traverse relationships out to specified depth
    - Return all nodes and edges in format ready for visualization libraries
    """
    start_time = datetime.utcnow()
    
    try:
        # Strategy: get all entities, find those matching query, then expand
        # This approach is simpler and avoids the path unnesting issues
        
        # Step 1: Find all matching entities
        match_conditions = [
            "(n:Entity AND (toLower(n.name) CONTAINS toLower($q) OR toLower(n.description) CONTAINS toLower($q)))"
        ]
        params = {"q": q, "limit": limit}
        if user_id:
            match_conditions.append("n.user_id = $user_id")
            params["user_id"] = user_id
        
        where_clause = "WHERE " + " OR ".join(match_conditions)
        
        # Get seed nodes
        seed_query = f"""
        MATCH (n)
        {where_clause}
        RETURN
            elementId(n) AS node_id,
            CASE WHEN n.name IS NOT NULL THEN n.name ELSE left(n.content, 50) END AS name,
            n.description AS description,
            labels(n) AS labels
        LIMIT $limit
        """
        
        seeds = neo4j_service.run_query(seed_query, params)
        
        # Collect seed node ids
        seed_ids = [str(s["node_id"]) for s in seeds]
        
        if not seed_ids:
            # If no entities match, try memories
            match_conditions = [
                "(m:Memory AND toLower(m.content) CONTAINS toLower($q))"
            ]
            where_clause = "WHERE " + " AND ".join(match_conditions)
            if user_id:
                where_clause += " AND m.user_id = $user_id"
            
            seed_query = f"""
            MATCH (m)
            {where_clause}
            RETURN
                elementId(m) AS node_id,
                left(m.content, 50) AS name,
                m.content AS description,
                labels(m) AS labels
            LIMIT $limit
            """
            seeds = neo4j_service.run_query(seed_query, params)
            seed_ids = [str(s["node_id"]) for s in seeds]
        
        if not seeds:
            # No results found
            end_time = datetime.utcnow()
            took_ms = int((end_time - start_time).total_seconds() * 1000)
            return GraphSubgraphResponse(
                query=q,
                graph=GraphData(nodes=[], edges=[]),
                took_ms=took_ms
            )
        
        # Step 2: Get all nodes and relationships within depth from any seed
        nodes = []
        edges = []
        node_ids = set()
        edge_ids = set()
        edge_id_counter = 0
        
        # First collect all unique nodes from the path
        all_nodes_query = f"""
        MATCH path = (n)-[*..{depth}]-(m)
        WHERE elementId(n) IN $seed_ids
        UNWIND nodes(path) AS node
        RETURN DISTINCT
            elementId(node) AS id,
            CASE WHEN node.name IS NOT NULL THEN node.name ELSE left(node.content, 50) END AS name,
            labels(node) AS labels
        """
        all_nodes = neo4j_service.run_query(all_nodes_query, {"seed_ids": seed_ids})
        
        for node in all_nodes:
            node_id = str(node["id"])
            if node_id not in node_ids:
                node_ids.add(node_id)
                labels = node.get("labels", ["Node"])
                primary_label = labels[0] if labels else "Node"
                name = node.get("name", node_id)
                
                nodes.append(GraphNode(
                    id=node_id,
                    label=str(name)[:20],
                    title=str(name),
                    group=primary_label,
                    color=_get_color_for_type(primary_label),
                    size=15 if "Memory" in labels else 8
                ))
        
        # Now collect all unique relationships
        all_rels_query = f"""
        MATCH path = (n)-[r*..{depth}]-(m)
        WHERE elementId(n) IN $seed_ids
        UNWIND r AS rel
        RETURN DISTINCT
            elementId(startNode(rel)) AS start_id,
            elementId(endNode(rel)) AS end_id,
            type(rel) AS rel_type
        """
        all_rels = neo4j_service.run_query(all_rels_query, {"seed_ids": seed_ids})
        
        for rel in all_rels:
            start_id = str(rel["start_id"])
            end_id = str(rel["end_id"])
            rel_type = rel.get("rel_type", "RELATED_TO")
            
            # Avoid duplicates
            edge_key = (start_id, end_id, rel_type)
            if edge_key not in edge_ids and start_id in node_ids and end_id in node_ids:
                edge_ids.add(edge_key)
                edges.append(GraphEdge(
                    id=f"e_{edge_id_counter}",
                    from_=start_id,
                    to=end_id,
                    label=rel_type,
                    arrows="to"
                ))
                edge_id_counter += 1
        
        # Calculate timing
        end_time = datetime.utcnow()
        took_ms = int((end_time - start_time).total_seconds() * 1000)
        
        return GraphSubgraphResponse(
            query=q,
            graph=GraphData(nodes=nodes, edges=edges),
            took_ms=took_ms
        )
        
    except Exception as e:
        logger.error(f"Failed to get subgraph: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get subgraph: {e}")


# Recent memories response model
class RecentMemory(BaseModel):
    id: str
    content: str
    created_at: str
    source: Optional[str]

class RecentMemoriesResponse(BaseModel):
    memories: List[RecentMemory]
    total: int

@router.get(
    "/recent",
    response_model=RecentMemoriesResponse,
    summary="Get recent memories",
    description="Get most recently added memories for dashboard display"
)
async def get_recent_memories(
    limit: int = Query(10, description="Number of recent memories to return", ge=1, le=50),
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    neo4j_service: Neo4jService = Depends(_get_neo4j_service),
):
    """Get recent memories for dashboard display"""
    try:
        conditions = []
        params = {"limit": limit}
        
        if user_id:
            conditions.append("m.user_id = $user_id")
            params["user_id"] = user_id
        
        where_clause = ""
        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)
        
        query = f"""
        MATCH (m:Memory)
        {where_clause}
        RETURN m.id AS id, LEFT(m.content, 200) AS content, m.created_at AS created_at, m.source AS source
        ORDER BY m.created_at DESC
        LIMIT $limit
        """
        
        results = neo4j_service.run_query(query, params)
        
        memories = []
        for record in results:
            memories.append(RecentMemory(
                id=record["id"],
                content=record["content"],
                created_at=str(record["created_at"]),
                source=record.get("source")
            ))
        
        # Get total count
        count_query = "MATCH (m:Memory) " + where_clause + " RETURN count(m) as total"
        count_result = neo4j_service.run_query(count_query, params)
        total = count_result[0]["total"] if count_result else len(memories)
        
        return RecentMemoriesResponse(
            memories=memories,
            total=total
        )
        
    except Exception as e:
        logger.error(f"Failed to get recent memories: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get recent memories: {e}")