"""
ClawMind v2 - Pydantic Models & Schemas
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from enum import Enum
import uuid


# ============= Enums =============

class IngestSource(str, Enum):
    """Source of the ingested content"""
    OPENCLAW = "openclaw"
    API = "api"
    WEBHOOK = "webhook"
    IMPORT = "import"


class ContentType(str, Enum):
    """Type of content"""
    TEXT = "text"
    MARKDOWN = "markdown"
    HTML = "html"
    JSON = "json"


class EntityType(str, Enum):
    """Types of entities in knowledge graph"""
    PERSON = "person"
    ORGANIZATION = "organization"
    TECHNOLOGY = "technology"
    PROJECT = "project"
    CONCEPT = "concept"
    LOCATION = "location"
    EVENT = "event"
    DOCUMENT = "document"


class RelationType(str, Enum):
    """Types of relations in knowledge graph"""
    USES = "USES"
    MENTIONS = "MENTIONS"
    RELATED_TO = "RELATED_TO"
    PART_OF = "PART_OF"
    CREATED_BY = "CREATED_BY"
    DEPENDS_ON = "DEPENDS_ON"
    IMPLEMENTS = "IMPLEMENTS"
    LEARNS_FROM = "LEARNS_FROM"


class ProcessingStatus(str, Enum):
    """Status of content processing"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


# ============= Request Schemas =============

class IngestRequest(BaseModel):
    """Request schema for ingesting content"""
    content: str = Field(..., min_length=1, description="The raw content to ingest")
    source: IngestSource = Field(default=IngestSource.API, description="Source of the content")
    content_type: ContentType = Field(default=ContentType.TEXT, description="Format of the content")
    timestamp: Optional[datetime] = Field(default=None, description="Custom timestamp (default: now)")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional metadata")
    session_id: Optional[str] = Field(default=None, description="Session identifier for grouping")
    user_id: Optional[str] = Field(default=None, description="User identifier")
    
    @field_validator('timestamp', mode='before')
    @classmethod
    def set_default_timestamp(cls, v):
        return v or datetime.utcnow()


class IngestBatchRequest(BaseModel):
    """Request schema for batch ingesting"""
    items: List[IngestRequest] = Field(..., min_length=1, max_length=100)
    

class QueryRequest(BaseModel):
    """Request schema for querying knowledge"""
    q: str = Field(..., min_length=1, description="Query string")
    mode: Literal["semantic", "graph", "hybrid"] = Field(default="hybrid", description="Search mode")
    user_id: Optional[str] = Field(default=None, description="Filter by user")
    limit: int = Field(default=10, ge=1, le=100, description="Maximum results")
    include_graph: bool = Field(default=False, description="Include graph visualization data")
    

# ============= Response Schemas =============

class IngestResponse(BaseModel):
    """Response schema for ingest operation"""
    id: str = Field(..., description="Unique ID for this ingest operation")
    status: ProcessingStatus = Field(..., description="Current processing status")
    message: str = Field(..., description="Human-readable status message")
    created_at: datetime = Field(..., description="Timestamp of creation")
    estimated_completion: Optional[datetime] = Field(default=None, description="Estimated completion time")
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "ing_abc123",
                "status": "processing",
                "message": "Content queued for processing",
                "created_at": "2024-03-19T10:30:00Z"
            }
        }


class Entity(BaseModel):
    """Entity in the knowledge graph"""
    id: str = Field(..., description="Unique entity ID")
    name: str = Field(..., description="Entity name")
    type: EntityType = Field(..., description="Entity type")
    properties: Dict[str, Any] = Field(default_factory=dict, description="Additional properties")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Extraction confidence")
    

class Relation(BaseModel):
    """Relation in the knowledge graph"""
    id: str = Field(..., description="Unique relation ID")
    source: str = Field(..., description="Source entity ID")
    target: str = Field(..., description="Target entity ID")
    type: RelationType = Field(..., description="Relation type")
    properties: Dict[str, Any] = Field(default_factory=dict, description="Additional properties")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Extraction confidence")
    

class QueryResult(BaseModel):
    """Single query result item"""
    id: str = Field(..., description="Item ID")
    type: Literal["memory", "entity", "relation", "document"] = Field(..., description="Result type")
    content: str = Field(..., description="Text content or description")
    score: float = Field(..., ge=0.0, le=1.0, description="Relevance score")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    

class QueryResponse(BaseModel):
    """Response schema for query operation"""
    query: str = Field(..., description="Original query")
    answer: str = Field(..., description="Generated answer/summary")
    results: List[QueryResult] = Field(default_factory=list, description="Search results")
    entities: List[Entity] = Field(default_factory=list, description="Related entities")
    relations: List[Relation] = Field(default_factory=list, description="Related relations")
    graph_data: Optional[Dict[str, Any]] = Field(default=None, description="Graph visualization data")
    took_ms: int = Field(..., description="Query execution time in milliseconds")
    

class ExtractedEntity(BaseModel):
    """Entity extracted by LLM"""
    name: str = Field(..., description="Entity name")
    type: str = Field(..., description="Entity type (Person, Organization, Technology, etc.)")
    description: str = Field(default="", description="Brief description")
    confidence: float = Field(default=0.7, ge=0.0, le=1.0, description="Extraction confidence")
    properties: Dict[str, Any] = Field(default_factory=dict, description="Additional properties")
    

class ExtractedRelation(BaseModel):
    """Relation extracted by LLM"""
    source: str = Field(..., description="Source entity name")
    target: str = Field(..., description="Target entity name")
    type: str = Field(..., description="Relation type")
    description: str = Field(default="", description="Brief description")
    confidence: float = Field(default=0.6, ge=0.0, le=1.0, description="Extraction confidence")
    

class HealthResponse(BaseModel):
    """Health check response"""
    status: str = Field(..., description="Overall health status")
    version: str = Field(..., description="API version")
    components: Dict[str, Dict[str, Any]] = Field(..., description="Component health details")
    timestamp: datetime = Field(..., description="Health check timestamp")


class ExtractionRequest(BaseModel):
    """Request schema for entity and relation extraction"""
    content: str = Field(..., min_length=1, description="Text content to extract entities from")
    user_id: Optional[str] = Field(default=None, description="User identifier")
    force_model: Optional[Literal["small", "big"]] = Field(default=None, description="Force specific model (skip routing)")


class ExtractionResponse(BaseModel):
    """Response schema for extraction operation"""
    success: bool = Field(..., description="Whether extraction succeeded")
    model_routed_to: str = Field(..., description="Which model was routed to")
    routing_reason: str = Field(..., description="Reason for this routing decision")
    entities: List[ExtractedEntity] = Field(default_factory=list, description="Extracted entities")
    relations: List[str] = Field(default_factory=list, description="Extracted relations (format: 'Source TYPE Target')")
    took_ms: int = Field(..., description="Extraction time in milliseconds")
    message: str = Field(..., description="Status message")
    error: Optional[str] = Field(default=None, description="Error message if failed")
