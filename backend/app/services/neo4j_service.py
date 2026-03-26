"""
ClawMind v2 - Neo4j Graph Database Service
"""
from neo4j import GraphDatabase, Driver, Session, Transaction
from neo4j.exceptions import Neo4jError, ServiceUnavailable
from typing import List, Dict, Any, Optional, Callable, Tuple
from contextlib import contextmanager
import logging
from datetime import datetime

from app.core.config import settings
from app.core.exceptions import GraphDatabaseException
from app.services.developmental_memory import ExperienceNode, ExperienceType, OutcomeType

logger = logging.getLogger(__name__)


class Neo4jService:
    """
    Neo4j graph database service with connection pooling and transaction management.
    
    Features:
    - Connection pooling
    - Automatic connection health checks
    - Context managers for sessions
    - Error handling
    - **High Availability**: If primary (remote) fails after 3 retries,
      automatically fallback to local Neo4j clawmind database
    """
    
    def __init__(self):
        self._driver: Optional[Driver] = None
        self._initialized = False
        self._failed_attempts: int = 0
        self._max_retries_before_fallback: int = 3
        self._using_fallback: bool = False
        
    async def initialize(self):
        """Initialize the Neo4j connection
        If primary fails after 3 retries, automatically fallback to local
        """
        if self._initialized:
            return
            
        # First try primary configuration
        primary_uri = settings.NEO4J_URI
        primary_user = settings.NEO4J_USER
        primary_pass = settings.NEO4J_PASSWORD
        primary_db = settings.NEO4J_DATABASE
        
        # Fallback configuration (local Neo4j)
        fallback_uri = "bolt://localhost:7687"
        fallback_user = "neo4j"
        fallback_pass = "clawmind123"
        fallback_db = "clawmind"
        
        try:
            logger.info(f"Connecting to primary Neo4j at {primary_uri}")
            
            self._driver = GraphDatabase.driver(
                primary_uri,
                auth=(primary_user, primary_pass),
                max_connection_pool_size=50,
                connection_acquisition_timeout=30,
                connection_timeout=30
            )
            
            # Verify connection
            self._driver.verify_connectivity()
            
            # Initialize schema
            await self._init_schema()
            
            self._initialized = True
            self._using_fallback = False
            logger.info("✅ Primary Neo4j connection established successfully")
            
        except (ServiceUnavailable, Neo4jError) as e:
            self._failed_attempts += 1
            logger.warning(
                f"⚠️ Primary Neo4j connection failed (attempt {self._failed_attempts}/{self._max_retries_before_fallback}): {e}"
            )
            
            # If we haven't reached max retries, re-raise to let caller handle
            if self._failed_attempts < self._max_retries_before_fallback:
                raise GraphDatabaseException(
                    message=f"Cannot connect to primary Neo4j at {primary_uri}. "
                            f"Attempt {self._failed_attempts}/{self._max_retries_before_fallback}.",
                    details={"original_error": str(e), "failed_attempts": self._failed_attempts}
                )
            
            # Max retries reached - fallback to local
            logger.warning("🔄 Max retries reached, falling back to local Neo4j (bolt://localhost:7687 / clawmind)")
            
            try:
                self._driver = GraphDatabase.driver(
                    fallback_uri,
                    auth=(fallback_user, fallback_pass),
                    max_connection_pool_size=50,
                    connection_acquisition_timeout=30,
                    connection_timeout=30
                )
                
                self._driver.verify_connectivity()
                
                # Schema already initialized on local when we imported data
                self._initialized = True
                self._using_fallback = True
                
                logger.info("✅ Fallback to local Neo4j successful! Database: clawmind")
                
            except Exception as fallback_e:
                logger.error(
                    f"❌ Both primary and fallback Neo4j connections failed. "
                    f"Primary error: {e}, Fallback error: {fallback_e}"
                )
                raise GraphDatabaseException(
                    message=f"Both primary and fallback Neo4j connections failed. "
                            f"Primary: {primary_uri}, Fallback: {fallback_uri}",
                    details={
                        "primary_error": str(e),
                        "fallback_error": str(fallback_e),
                        "failed_attempts": self._failed_attempts
                    }
                )
        except Exception as e:
            logger.error(f"Neo4j error during initialization: {e}")
            raise GraphDatabaseException(
                message=f"Neo4j initialization failed: {e.message}",
                details={"code": e.code}
            )
    
    async def close(self):
        """Close the Neo4j connection"""
        if self._driver:
            logger.info("Closing Neo4j connection")
            self._driver.close()
            self._driver = None
            self._initialized = False
    
    @contextmanager
    def session(self):
        """Context manager for Neo4j sessions"""
        if not self._driver:
            raise GraphDatabaseException(
                message="Neo4j not initialized. Call initialize() first."
            )
        
        # Use correct database based on fallback state
        if self._using_fallback:
            database = "clawmind"
        else:
            database = settings.NEO4J_DATABASE
        
        session = self._driver.session(database=database)
        try:
            yield session
        finally:
            session.close()
    
    def run_query(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Execute a Cypher query and return results.
        
        Args:
            query: Cypher query string
            parameters: Query parameters
            
        Returns:
            List of result records as dictionaries
        """
        parameters = parameters or {}
        
        try:
            with self.session() as session:
                result = session.run(query, parameters)
                # Convert to list of dictionaries
                records = []
                for record in result:
                    record_dict = {}
                    for key, value in record.items():
                        # Handle Neo4j node/relationship types
                        if hasattr(value, 'items'):
                            # It's a Node or Relationship
                            record_dict[key] = dict(value.items())
                            record_dict['_id'] = value.id
                            record_dict['_labels'] = list(value.labels) if hasattr(value, 'labels') else []
                        else:
                            record_dict[key] = value
                    records.append(record_dict)
                return records
                
        except ServiceUnavailable as e:
            # Connection is dead (Neo4j Aura idle disconnect), try to reconnect
            logger.warning(f"Neo4j connection unavailable: {e}, attempting reconnect...")
            self._failed_attempts += 1
            
            try:
                # Close old connection
                if self._driver:
                    self._driver.close()
                    self._driver = None
                self._initialized = False
                
                # Reconnect (will automatically fallback to local if needed)
                import asyncio
                asyncio.run(self.initialize())
                
                # Retry query after reconnect
                with self.session() as session:
                    result = session.run(query, parameters)
                    records = []
                    for record in result:
                        record_dict = {}
                        for key, value in record.items():
                            if hasattr(value, 'items'):
                                record_dict[key] = dict(value.items())
                                record_dict['_id'] = value.id
                                record_dict['_labels'] = list(value.labels) if hasattr(value, 'labels') else []
                            else:
                                record_dict[key] = value
                        records.append(record_dict)
                                
                if self._using_fallback:
                    logger.info("✅ Query succeeded using fallback local Neo4j")
                else:
                    logger.info("✅ Neo4j reconnect successful, query retry succeeded")
                    
                return records
                    
            except Exception as reconnect_error:
                logger.error(f"❌ Neo4j reconnect failed: {reconnect_error}")
                raise GraphDatabaseException(
                    message=f"Query execution failed after reconnect: {str(reconnect_error)}",
                    details={"original_error": str(e), "reconnect_error": str(reconnect_error), "query": query}
                )
                
        except Neo4jError as e:
            logger.error(f"Neo4j query error: {e}\nQuery: {query}\nParameters: {parameters}")
            raise GraphDatabaseException(
                message=f"Query execution failed: {e.message}",
                details={"code": e.code, "query": query}
            )
    
    def run_write_query(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Execute a write query (CREATE, MERGE, DELETE, etc.).
        
        Returns:
            Dictionary with counters (nodes_created, relationships_created, etc.)
        """
        parameters = parameters or {}
        
        try:
            with self.session() as session:
                result = session.run(query, parameters)
                summary = result.consume()
                
                return {
                    "nodes_created": summary.counters.nodes_created,
                    "nodes_deleted": summary.counters.nodes_deleted,
                    "relationships_created": summary.counters.relationships_created,
                    "relationships_deleted": summary.counters.relationships_deleted,
                    "properties_set": summary.counters.properties_set,
                    "labels_added": summary.counters.labels_added
                }
                
        except ServiceUnavailable as e:
            # Connection is dead (Neo4j Aura idle disconnect), try to reconnect
            logger.warning(f"Neo4j connection unavailable: {e}, attempting reconnect...")
            self._failed_attempts += 1
            
            try:
                # Close old connection
                if self._driver:
                    self._driver.close()
                    self._driver = None
                self._initialized = False
                
                # Reconnect (will automatically fallback to local if needed)
                import asyncio
                asyncio.run(self.initialize())
                
                # Retry query after reconnect
                with self.session() as session:
                    result = session.run(query, parameters)
                    summary = result.consume()
                    
                if self._using_fallback:
                    logger.info("✅ Write query succeeded using fallback local Neo4j")
                else:
                    logger.info("✅ Neo4j reconnect successful, query retry succeeded")
                    
                return {
                    "nodes_created": summary.counters.nodes_created,
                    "nodes_deleted": summary.counters.nodes_deleted,
                    "relationships_created": summary.counters.relationships_created,
                    "relationships_deleted": summary.counters.relationships_deleted,
                    "properties_set": summary.counters.properties_set,
                    "labels_added": summary.counters.labels_added
                }
                    
            except Exception as reconnect_error:
                logger.error(f"❌ Neo4j reconnect failed: {reconnect_error}")
                raise GraphDatabaseException(
                    message=f"Query execution failed after reconnect: {str(reconnect_error)}",
                    details={"original_error": str(e), "reconnect_error": str(reconnect_error), "query": query}
                )
                
        except Neo4jError as e:
            logger.error(f"Neo4j write query error: {e}\nQuery: {query}\nParameters: {parameters}")
            raise GraphDatabaseException(
                message=f"Query execution failed: {e.message}",
                details={"code": e.code, "query": query}
            )
    
    async def _init_schema(self):
        """Initialize Neo4j schema - create indexes and constraints"""
        if not self._driver:
            return
            
        try:
            with self.session() as session:
                # Create indexes for common queries
                indexes = [
                    "CREATE INDEX memory_user_id IF NOT EXISTS FOR (m:Memory) ON (m.user_id)",
                    "CREATE INDEX memory_created_at IF NOT EXISTS FOR (m:Memory) ON (m.created_at)",
                    "CREATE INDEX memory_source IF NOT EXISTS FOR (m:Memory) ON (m.source)",
                    "CREATE INDEX entity_name IF NOT EXISTS FOR (e:Entity) ON (e.name)",
                    "CREATE INDEX entity_type IF NOT EXISTS FOR (e:Entity) ON (e.type)",
                ]
                
                for index_query in indexes:
                    session.run(index_query)
                    
                # Create vector index for semantic search (Neo4j 5.11+)
                # Check if vector index already exists before creating
                try:
                    # Create vector index on Memory embeddings
                    # Dimension: 768 for nomic-embed-text
                    session.run("""
                    CREATE VECTOR INDEX memory_embedding IF NOT EXISTS
                    FOR (m:Memory)
                    ON (m.embedding)
                    OPTIONS {indexConfig: {
                        `vector.dimensions`: 768,
                        `vector.similarity_function`: 'cosine'
                    }}
                    """)
                    logger.info("Vector index 'memory_embedding' created")
                except Neo4jError as e:
                    if "already exists" in str(e) or "already there" in str(e):
                        logger.info("Vector index already exists")
                    else:
                        logger.warning(f"Vector index creation warning: {e}")
                        # Vector index is optional, continue
                    
                logger.info("Neo4j schema initialized")
                
        except Neo4jError as e:
            logger.warning(f"Schema initialization warning: {e}")
            # Non-critical, continue
    
    def health_check(self) -> Dict[str, Any]:
        """
        Health check for Neo4j service.
        
        Returns:
            Health status dictionary
        """
        try:
            if not self._initialized:
                return {
                    "status": "unhealthy",
                    "database": "not_initialized"
                }
            
            # Run a simple query
            result = self.run_query("RETURN 1 as test")
            
            return {
                "status": "healthy",
                "database": settings.NEO4J_DATABASE,
                "uri": settings.NEO4J_URI
            }
            
        except Exception as e:
            return {
                "status": "unhealthy",
                "database": settings.NEO4J_DATABASE,
                "error": str(e)
            }

    # ========== DevelopmentalMemory - ExperienceNode operations ==========

    def store_experience(self, experience: ExperienceNode) -> None:
        """Store an ExperienceNode to Neo4j"""
        query = """
        MERGE (e:ExperienceNode {id: $id})
        SET e.experience_type = $experience_type
        SET e.context = $context
        SET e.user_id = $user_id
        SET e.user_pattern = $user_pattern
        SET e.strategy_used = $strategy_used
        SET e.outcome = $outcome
        SET e.confidence = $confidence
        SET e.occurrence_count = $occurrence_count
        SET e.positive_count = $positive_count
        SET e.negative_count = $negative_count
        SET e.created_at = datetime($created_at)
        SET e.updated_at = datetime($updated_at)
        WITH e
        MATCH (u:User {id: $user_id})
        MERGE (u)-[:HAS_EXPERIENCE]->(e)
        """
        params = {
            "id": experience.id,
            "experience_type": experience.experience_type.value if hasattr(experience.experience_type, 'value') else experience.experience_type,
            "context": experience.context,
            "user_id": experience.user_id,
            "user_pattern": experience.user_pattern,
            "strategy_used": experience.strategy_used,
            "outcome": experience.outcome.value if hasattr(experience.outcome, 'value') else experience.outcome,
            "confidence": experience.confidence,
            "occurrence_count": experience.occurrence_count,
            "positive_count": experience.positive_count,
            "negative_count": experience.negative_count,
            "created_at": int(experience.created_at.timestamp()),
            "updated_at": int(experience.updated_at.timestamp()),
        }
        self.run_write_query(query, params)

    def get_user_experiences(
        self,
        user_id: str,
        experience_type: Optional[ExperienceType] = None,
    ) -> List[Dict[str, Any]]:
        """Get all experiences for a user"""
        query = """
        MATCH (u:User {id: $user_id})-[:HAS_EXPERIENCE]->(e:ExperienceNode)
        """
        where_clauses = []
        params = {"user_id": user_id}

        if experience_type:
            where_clauses.append("e.experience_type = $experience_type")
            params["experience_type"] = experience_type.value if hasattr(experience_type, 'value') else experience_type

        if where_clauses:
            query += " WHERE " + " AND ".join(where_clauses)

        query += " ORDER BY e.confidence * (e.positive_count * 1.0 / e.occurrence_count) DESC"

        return self.run_query(query, params)

    def update_experience_outcome(
        self,
        exp_id: str,
        outcome: OutcomeType,
        confidence: float,
    ) -> None:
        """Update experience outcome and confidence"""
        query = """
        MATCH (e:ExperienceNode {id: $exp_id})
        SET e.occurrence_count = e.occurrence_count + 1
        SET e.confidence = (e.confidence * (e.occurrence_count) + $confidence) / (e.occurrence_count + 1)
        """
        if outcome == OutcomeType.POSITIVE:
            query += " SET e.positive_count = e.positive_count + 1"
        elif outcome == OutcomeType.NEGATIVE:
            query += " SET e.negative_count = e.negative_count + 1"
        query += " SET e.updated_at = datetime($updated_at)"

        params = {
            "exp_id": exp_id,
            "confidence": confidence,
            "updated_at": int(datetime.utcnow().timestamp()),
        }
        self.run_write_query(query, params)

    def get_successful_strategies(
        self,
        user_id: str,
        context: str,
        min_success_rate: float = 0.6,
        limit: int = 5,
    ) -> List[Tuple[str, float]]:
        """Get successful strategies for context ordered by success rate"""
        query = """
        MATCH (u:User {id: $user_id})-[:HAS_EXPERIENCE]->(e:ExperienceNode)
        WHERE e.context CONTAINS $context
        AND (e.positive_count * 1.0 / e.occurrence_count) >= $min_rate
        RETURN e.strategy_used, (e.positive_count * 1.0 / e.occurrence_count) as success_rate
        ORDER BY success_rate DESC
        LIMIT $limit
        """
        params = {
            "user_id": user_id,
            "context": context,
            "min_success_rate": min_success_rate,
            "limit": limit,
        }
        results = self.run_query(query, params)
        return [(r["e.strategy_used"], r["success_rate"]) for r in results]

    def similarity_search(
        self,
        embedding: List[float],
        top_k: int = 5,
        threshold: float = 0.5,
    ) -> List[Tuple[str, float]]:
        """Vector similarity search for similar questions/contexts"""
        query = """
        CALL db.index.vector.queryNodes($index_name, $top_k, $embedding)
        YIELD node, score
        WHERE score >= $threshold
        RETURN node.text as text, score
        ORDER BY score DESC
        """
        params = {
            "index_name": "memory_embedding",
            "embedding": embedding,
            "top_k": top_k,
            "threshold": threshold,
        }
        results = self.run_query(query, params)
        return [(r["text"], r["score"]) for r in results]
