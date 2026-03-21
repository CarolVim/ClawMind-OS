"""
ClawMind v2 - Neo4j Graph Database Service
"""
from neo4j import GraphDatabase, Driver, Session, Transaction
from neo4j.exceptions import Neo4jError, ServiceUnavailable
from typing import List, Dict, Any, Optional, Callable
from contextlib import contextmanager
import logging
from datetime import datetime

from app.core.config import settings
from app.core.exceptions import GraphDatabaseException

logger = logging.getLogger(__name__)


class Neo4jService:
    """
    Neo4j graph database service with connection pooling and transaction management.
    
    Features:
    - Connection pooling
    - Automatic connection health checks
    - Context managers for sessions
    - Error handling
    """
    
    def __init__(self):
        self._driver: Optional[Driver] = None
        self._initialized = False
        
    async def initialize(self):
        """Initialize the Neo4j connection"""
        if self._initialized:
            return
            
        try:
            logger.info(f"Connecting to Neo4j at {settings.NEO4J_URI}")
            
            self._driver = GraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
                max_connection_pool_size=50,
                connection_acquisition_timeout=30,
                connection_timeout=30
            )
            
            # Verify connection
            self._driver.verify_connectivity()
            
            # Initialize schema
            await self._init_schema()
            
            self._initialized = True
            logger.info("Neo4j connection established successfully")
            
        except ServiceUnavailable as e:
            logger.error(f"Neo4j service unavailable: {e}")
            raise GraphDatabaseException(
                message=f"Cannot connect to Neo4j at {settings.NEO4J_URI}. "
                        f"Please ensure Neo4j is running.",
                details={"original_error": str(e)}
            )
        except Neo4jError as e:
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
        
        session = self._driver.session(database=settings.NEO4J_DATABASE)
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
