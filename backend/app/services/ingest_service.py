"""
ClawMind v2 - Ingest Service
Handles content ingestion, entity extraction, and graph persistence.
"""
import logging
import time
from typing import Dict, Any, List, Optional
from datetime import datetime
from uuid import uuid4

from app.services.neo4j_service import Neo4jService
from app.services.llm_extractor_optimized import OptimizedLLMEntityExtractor
from app.services.architect_optimized_extractor import ArchitectOptimizedExtractor
from app.services.algorithm_optimized_extractor import AlgorithmOptimizedExtractor
from app.services.two_stage_extractor import TwoStageEntityExtractor
from app.services.ollama_embedding import OllamaEmbeddingService
from app.services.content_classifier import ContentClassifier
from app.models.schemas import IngestRequest, IngestResponse, ProcessingStatus
from app.core.exceptions import ValidationException, EntityExtractionException
from app.core.config import settings

logger = logging.getLogger(__name__)


class IngestService:
    """
    Service for ingesting content into ClawMind knowledge graph.
    
    Flow:
    1. Receive content via /ingest API
    2. Validate and preprocess
    3. Extract entities and relations (LLM or rule-based)
    4. Persist to Neo4j
    5. Return result
    """
    
    def __init__(self, neo4j_service: Neo4jService, use_llm: bool = False):
        self.neo4j = neo4j_service
        self.use_llm = use_llm
        self._initialized = False
        self.llm_extractor = None
        self.optimized_llm_extractor = None
        self.architect_optimized_extractor = None
        self.algorithm_optimized_extractor = None
        self.two_stage_extractor = None
        self.embedding_service = None
        self.content_classifier = None
        self.content_screener = None
        # Enable embedding when Ollama is enabled
        self._enable_embedding = settings.OLLAMA_ENABLED
        # Enable auto classification when LLM is enabled
        self._enable_classification = use_llm and settings.OLLAMA_ENABLED
        # Enable content screening when LLM is enabled
        self._enable_screening = use_llm and settings.OLLAMA_ENABLED
        
    async def initialize(self):
        """Initialize the ingest service"""
        if self._initialized:
            return
            
        # Ensure Neo4j is initialized
        await self.neo4j.initialize()
        
        # Initialize LLM extractor if enabled - use TWO-STAGE pipeline:
        # 1. Small model fast extraction with retries
        # 2. Big model fallback if small fails
        # 3. Robust JSON parsing with regex fallback
        if self.use_llm:
            try:
                self.two_stage_extractor = TwoStageEntityExtractor()
                self.two_stage_extractor.initialize()
                logger.info("✅ TWO-STAGE Entity Extractor enabled (small model fast + big model fallback)")
            except Exception as e:
                logger.warning(f"❌ Failed to initialize two-stage extractor: {e}. Falling back to rule-based extraction.")
                self.use_llm = False
        
        # Initialize embedding service when Ollama is enabled
        if self._enable_embedding:
            try:
                self.embedding_service = OllamaEmbeddingService()
                self.embedding_service.initialize()
                # Test health check (must await async method)
                if await self.embedding_service.health_check():
                    logger.info("✅ Ollama Embedding Service enabled for semantic search")
                else:
                    logger.warning("⚠️  Ollama Embedding Service health check failed")
                    self._enable_embedding = False
            except Exception as e:
                logger.warning(f"❌ Failed to initialize embedding service: {e}. Semantic search disabled.")
                self._enable_embedding = False
        
        # Initialize content classifier when LLM is enabled
        if self._enable_classification:
            try:
                from app.services.content_classifier import ContentClassifier
                from openai import OpenAI
                self.content_classifier = ContentClassifier()
                self.content_classifier.initialize()
                logger.info("✅ Content Classifier enabled for auto-categorization")
            except Exception as e:
                logger.warning(f"❌ Failed to initialize content classifier: {e}. Auto-categorization disabled.")
                self._enable_classification = False
        
        # Initialize content screener when LLM is enabled
        if self._enable_screening:
            try:
                from app.services.content_screener import ContentScreener
                from openai import OpenAI
                self.content_screener = ContentScreener()
                self.content_screener.initialize()
                logger.info("✅ Content Screener enabled for automatic filtering")
            except Exception as e:
                logger.warning(f"❌ Failed to initialize content screener: {e}. Content filtering disabled.")
                self._enable_screening = False
        
        self._initialized = True
        logger.info(f"IngestService initialized (LLM: {'enabled' if self.use_llm else 'disabled'}, Embedding: {'enabled' if self._enable_embedding else 'disabled'}, Classification: {'enabled' if self._enable_classification else 'disabled'}, Screening: {'enabled' if self._enable_screening else 'disabled'})")
        
    async def ingest(self, request: IngestRequest) -> IngestResponse:
        """
        Main ingest entry point.
        
        Args:
            request: IngestRequest containing content and metadata
            
        Returns:
            IngestResponse with status and ID
        """
        start = time.time()
        try:
            # 1. Generate unique ID
            ingest_id = f"ing_{uuid4().hex[:12]}"
            
            logger.info(f"Starting ingest {ingest_id} from source {request.source}")
            
            # 2. Validate content
            if not request.content or not request.content.strip():
                raise ValidationException("Content cannot be empty")
            
            # 2.5 Screen content if screening enabled
            content_rejected = False
            screening_issues = []
            if self.use_llm and self.content_screener and self.two_stage_extractor:
                client = self.two_stage_extractor.client
                if client:
                    should_accept, score, issues, reason = await self.content_screener.screen(
                        request.content, client
                    )
                    if not should_accept:
                        content_rejected = True
                        screening_issues = issues
                        logger.info(f"Content rejected by screening: {issues} - {reason}")
            
            # 3. Preprocess content
            step1 = time.time()
            processed_content = self._preprocess_content(request)
            logger.info(f"[PERF] Preprocess took {(time.time() - step1)*1000:.2f}ms")
            
            # If content was rejected by screening, return error
            if content_rejected:
                logger.warning(f"Ingest {ingest_id} rejected: {screening_issues}")
                return IngestResponse(
                    id=ingest_id,
                    status=ProcessingStatus.FAILED,
                    message=f"Content rejected by content screening: {', '.join(screening_issues)}",
                    created_at=datetime.utcnow(),
                )
            
            # 4. Extract entities and relations (optimized with context)
            step2 = time.time()
            if self.use_llm:
                entities = await self._extract_entities_llm_optimized(processed_content, request)
                logger.info(f"[PERF] LLM extraction took {(time.time() - step2)*1000:.2f}ms")
            else:
                entities = self._extract_entities_simple(processed_content, request)
                logger.info(f"[PERF] Simple extraction took {(time.time() - step2)*1000:.2f}ms")
            
            # 5. Persist to Neo4j
            step3 = time.time()
            await self._persist_to_graph(ingest_id, entities, request)
            logger.info(f"[PERF] Neo4j persist took {(time.time() - step3)*1000:.2f}ms")
            
            total_time = (time.time() - start) * 1000
            logger.info(f"[PERF] Total ingest took {total_time:.2f}ms")
            
            # 性能警告
            if total_time > 100:
                logger.warning(f"[PERF] SLOW: Total ingest took {total_time:.2f}ms > 100ms")
            
            logger.info(f"Successfully completed ingest {ingest_id}")
            
            return IngestResponse(
                id=ingest_id,
                status=ProcessingStatus.COMPLETED,
                message=f"Successfully ingested content with {len(entities)} entities",
                created_at=datetime.utcnow(),
            )
            
        except ValidationException:
            raise
        except Exception as e:
            total_time = (time.time() - start) * 1000
            logger.error(f"[PERF] Ingest failed after {total_time:.2f}ms: {e}", exc_info=True)
            raise EntityExtractionException(
                message=f"Failed to process content: {str(e)}",
                details={"original_error": str(e)}
            )
            
    def _preprocess_content(self, request: IngestRequest) -> Dict[str, Any]:
        """
        Preprocess content based on content type.
        
        Returns:
            Dictionary with processed content and metadata
        """
        content = request.content
        
        # Basic preprocessing
        processed = {
            "original": content,
            "cleaned": content.strip(),
            "word_count": len(content.split()),
            "char_count": len(content),
            "timestamp": request.timestamp or datetime.utcnow(),
            "source": request.source,
            "user_id": request.user_id,
            "session_id": request.session_id,
        }
        
        return processed
        
    def _extract_entities_simple(
        self,
        processed: Dict[str, Any],
        request: IngestRequest
    ) -> List[Dict[str, Any]]:
        """
        Simple rule-based entity extraction for MVP.
        
        In production, this would use LLM for NER.
        """
        entities = []
        content = processed["cleaned"]
        timestamp = processed["timestamp"]
        
        # 1. Create main Memory node
        memory_id = f"mem_{uuid4().hex[:8]}"
        entities.append({
            "id": memory_id,
            "type": "Memory",
            "labels": ["Memory"],
            "properties": {
                "id": memory_id,
                "content": content,
                "word_count": processed["word_count"],
                "char_count": processed["char_count"],
                "source": processed["source"],
                "user_id": processed["user_id"],
                "session_id": processed["session_id"],
                "created_at": timestamp.isoformat() if isinstance(timestamp, datetime) else timestamp,
                "popularity": 0,
            }
        })
        
        # 2. Create User node if user_id provided
        if processed.get("user_id"):
            user_id = processed["user_id"]
            entities.append({
                "id": user_id,
                "type": "User",
                "labels": ["User"],
                "properties": {
                    "id": user_id,
                    "name": user_id,  # Placeholder
                }
            })
            # Relation: User -> CREATED -> Memory
            entities.append({
                "id": f"rel_{uuid4().hex[:8]}",
                "type": "Relation",
                "relation_type": "CREATED",
                "source": user_id,
                "target": memory_id,
                "properties": {"created_at": timestamp.isoformat() if isinstance(timestamp, datetime) else timestamp}
            })
        
        # 3. Simple keyword-based entity extraction
        # Look for technology keywords
        tech_keywords = ["Neo4j", "Redis", "Python", "FastAPI", "OpenClaw", 
                        "Docker", "Kubernetes", "GraphQL", "REST", "API"]
        
        for keyword in tech_keywords:
            if keyword.lower() in content.lower():
                entity_id = f"tech_{keyword.lower()}"
                # Check if already exists
                if not any(e.get("id") == entity_id for e in entities):
                    entities.append({
                        "id": entity_id,
                        "type": "Technology",
                        "labels": ["Technology", "Entity"],
                        "properties": {
                            "id": entity_id,
                            "name": keyword,
                            "category": "technology",
                        }
                    })
                    # Relation: Memory -> MENTIONS -> Technology
                    entities.append({
                        "id": f"rel_{uuid4().hex[:8]}",
                        "type": "Relation",
                        "relation_type": "MENTIONS",
                        "source": memory_id,
                        "target": entity_id,
                        "properties": {"confidence": 0.8}
                    })
        
        return entities
        
    async def _extract_entities_llm_optimized(
        self,
        processed: Dict[str, Any],
        request: IngestRequest
    ) -> List[Dict[str, Any]]:
        """
        Optimized LLM-based entity extraction with context.
        
        Uses cached system messages and existing entity context.
        """
        entities = []
        content = processed["cleaned"]
        timestamp = processed["timestamp"]
        user_id = processed.get("user_id")
        
        # 1. Create main Memory node
        memory_id = f"mem_{uuid4().hex[:8]}"
        entities.append({
            "id": memory_id,
            "type": "Memory",
            "labels": ["Memory"],
            "properties": {
                "id": memory_id,
                "content": content,
                "word_count": processed["word_count"],
                "char_count": processed["char_count"],
                "source": processed["source"],
                "user_id": user_id,
                "session_id": processed["session_id"],
                "created_at": timestamp.isoformat() if isinstance(timestamp, datetime) else timestamp,
            }
        })
        
        # 2. Create User node if user_id provided
        if user_id:
            entities.append({
                "id": user_id,
                "type": "User",
                "labels": ["User"],
                "properties": {
                    "id": user_id,
                    "name": user_id
                }
            })
            # Relation: User -> CREATED -> Memory
            entities.append({
                "id": f"rel_{uuid4().hex[:8]}",
                "type": "Relation",
                "relation_type": "CREATED",
                "source": user_id,
                "target": memory_id,
                "properties": {"created_at": timestamp.isoformat() if isinstance(timestamp, datetime) else timestamp}
            })
        
        # 3. TWO-STAGE LLM extraction with robust fallback and timeout
        if self.two_stage_extractor:
            try:
                # Add timeout protection for LLM extraction - can be slow for large content
                import asyncio
                llm_result = await asyncio.wait_for(
                    self._extract_with_two_stage(content),
                    timeout=300  # 5 minutes max for LLM extraction (large document)
                )
                if llm_result:
                    extracted_entities, extracted_relations = llm_result
                    
                    # Create nodes for extracted entities
                    entity_name_to_id = {}
                    for entity_data in extracted_entities:
                        entity_type = entity_data.get('type', 'Entity').capitalize()
                        entity_name = entity_data['name']
                        entity_id = f"{entity_type.lower()}_{entity_name.lower().replace(' ', '_')}"
                        
                        entity_name_to_id[entity_name] = entity_id
                        
                        entities.append({
                            "id": entity_id,
                            "type": entity_type,
                            "labels": [entity_type, "Entity"],
                            "properties": {
                                "id": entity_id,
                                "name": entity_name,
                                "description": entity_data.get('description', ''),
                                "confidence": entity_data.get('conf', 0.7),
                                **entity_data.get('properties', {})
                            }
                        })
                        
                        # Relation: Memory -> MENTIONS -> Entity
                        entities.append({
                            "id": f"rel_{uuid4().hex[:8]}",
                            "type": "Relation",
                            "relation_type": "MENTIONS",
                            "source": memory_id,
                            "target": entity_id,
                            "properties": {
                                "confidence": entity_data.get('conf', 0.7),
                                "created_at": timestamp.isoformat() if isinstance(timestamp, datetime) else timestamp
                            }
                        })
                    
                    # Create relations from LLM extraction
                    for rel_str in extracted_relations:
                        # Relation format: "Source TYPE Target"
                        parts = rel_str.split()
                        if len(parts) >= 3:
                            source_name = parts[0]
                            rel_type = parts[1]
                            target_name = " ".join(parts[2:])
                            if source_name in entity_name_to_id and target_name in entity_name_to_id:
                                source_id = entity_name_to_id[source_name]
                                target_id = entity_name_to_id[target_name]
                                
                                entities.append({
                                    "id": f"rel_{uuid4().hex[:8]}",
                                    "type": "Relation",
                                    "relation_type": rel_type,
                                    "source": source_id,
                                    "target": target_id,
                                    "properties": {
                                        "created_at": timestamp.isoformat() if isinstance(timestamp, datetime) else timestamp
                                    }
                                })
                    
                    logger.info(f"Two-stage LLM extraction: {len(extracted_entities)} entities, {len(extracted_relations)} relations")
            except asyncio.TimeoutError:
                logger.error(f"⏱️ LLM extraction timed out after 5 minutes, falling back to simple extraction")
                # Fallback to simple extraction - already added Memory and User
                entities.extend(self._extract_entities_simple(processed, request)[len(entities):])
            except Exception as e:
                logger.error(f"Two-stage LLM extraction failed, falling back to simple extraction: {e}")
                # Fallback to simple extraction - already added Memory and User
                entities.extend(self._extract_entities_simple(processed, request)[len(entities):])
        
        return entities
    
    async def _extract_with_two_stage(self, content: str):
        """Wrapper for two-stage extraction with proper error handling"""
        # Two-stage extraction:
        # 1. Small model tries fast extraction with retries
        # 2. Big model fallback if small fails
        # 3. Robust JSON parsing with regex fallback
        return self.two_stage_extractor.extract(content, max_retries=3)
        
    async def _persist_to_graph(
        self,
        ingest_id: str,
        entities: List[Dict[str, Any]],
        request: IngestRequest
    ):
        """
        Persist extracted entities to Neo4j.
        """
        logger.info(f"Persisting {len(entities)} entities to graph")
        
        # Separate nodes and relations
        nodes = [e for e in entities if e["type"] != "Relation"]
        relations = [e for e in entities if e["type"] == "Relation"]
        
        # Generate embedding for Memory content if embedding enabled
        # With timeout and error handling for large batch stability
        if self._enable_embedding and self.embedding_service:
            # Find all Memory nodes (there should be exactly one per ingest)
            # Update in-place in the nodes list
            memory_count = 0
            for i, node in enumerate(nodes):
                if "Memory" in node.get("labels", []):
                    memory_count += 1
                    content = node["properties"].get("content", "")
                    if content:
                        # Add timeout protection for embedding generation
                        # Ollama can be slow for large texts
                        try:
                            # Wrap in timeout to avoid hanging forever
                            import asyncio
                            embedding = await asyncio.wait_for(
                                self.embedding_service.embed_text(content),
                                timeout=120  # 2 minutes max for embedding
                            )
                            if embedding:
                                # Add embedding to Memory properties (update in place)
                                nodes[i]["properties"]["embedding"] = embedding
                                logger.info(f"✅ Generated embedding: {len(embedding)} dimensions for memory {node['id']}")
                        except asyncio.TimeoutError:
                            logger.warning(f"⏱️ Embedding timed out after 120s for {node['id']} (content too large). Skipping embedding but still saving without it.")
                            # Don't fail the whole ingest - just skip embedding
                        except Exception as e:
                            logger.warning(f"❌ Failed to generate embedding for {node['id']}: {e}. Skipping embedding but still saving content.")
                            # Don't fail the whole batch because embedding failed - content is still saved without embedding
            logger.info(f"Processed {memory_count} memory nodes for embedding")
        
        # Auto-classify content if classification enabled
        # With timeout protection for LLM calls
        if self._enable_classification and self.content_classifier and self.two_stage_extractor:
            # Use the already initialized OpenAI client from LLM extractor
            client = self.two_stage_extractor.client
            if client:
                # Find Memory nodes and classify
                for i, node in enumerate(nodes):
                    if "Memory" in node.get("labels", []):
                        content = node["properties"].get("content", "")
                        if content and len(content.strip()) > 10:
                            try:
                                # Add timeout to avoid hanging on slow LLM responses
                                import asyncio
                                category, confidence, reason = await asyncio.wait_for(
                                    self.content_classifier.classify(content, client),
                                    timeout=180  # 3 minutes max for classification
                                )
                                # Add classification to Memory properties
                                nodes[i]["properties"]["category"] = category
                                nodes[i]["properties"]["classification_confidence"] = confidence
                                nodes[i]["properties"]["classification_reason"] = reason
                                logger.info(f"✅ Classified memory {node['id']} as '{category}' (confidence: {confidence:.2f})")
                            except asyncio.TimeoutError:
                                logger.warning(f"⏱️ Classification timed out after 180s for {node['id']}. Skipping but still saving content.")
                                # Continue without classification - don't fail the whole ingest
                            except Exception as e:
                                logger.warning(f"❌ Failed to classify content for {node['id']}: {e}. Skipping but still saving content.")
                                # Continue without classification - don't fail the whole batch because of this
        
        # Create nodes
        for node in nodes:
            labels = ":".join(node["labels"])
            properties = node["properties"]
            
            # Build query using string concatenation (not f-string for Cypher)
            query = "MERGE (n:" + labels + " {id: $id}) ON CREATE SET n.created_at = datetime(), n += $properties ON MATCH SET n.updated_at = datetime(), n += $properties RETURN n"
            
            params = {"id": node["id"], "properties": properties}
            
            self.neo4j.run_write_query(query, params)
        
        # Create relations
        for rel in relations:
            rel_type = rel["relation_type"]
            # Build query using string concatenation
            query = "MATCH (source {id: $source_id}) MATCH (target {id: $target_id}) MERGE (source)-[r:" + rel_type + "]->(target) ON CREATE SET r.created_at = datetime(), r += $properties ON MATCH SET r.updated_at = datetime(), r += $properties RETURN r"
            
            params = {
                "source_id": rel["source"],
                "target_id": rel["target"],
                "properties": rel.get("properties", {})
            }
            
            self.neo4j.run_write_query(query, params)
        
        logger.info(f"Successfully persisted {len(nodes)} nodes and {len(relations)} relations")
