"""
ClawMind Entity Models - Core data structures for knowledge graph
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from enum import Enum


class EntityType(str, Enum):
    """Supported entity types in ClawMind"""
    PERSON = "person"
    ORGANIZATION = "organization"
    TECHNOLOGY = "technology"
    PROJECT = "project"
    CONCEPT = "concept"
    LOCATION = "location"
    EVENT = "event"
    DOCUMENT = "document"


class RelationType(str, Enum):
    """Supported relation types in ClawMind"""
    USES = "USES"
    MENTIONS = "MENTIONS"
    RELATED_TO = "RELATED_TO"
    PART_OF = "PART_OF"
    CREATED_BY = "CREATED_BY"
    DEPENDS_ON = "DEPENDS_ON"
    IMPLEMENTS = "IMPLEMENTS"
    LEARNS_FROM = "LEARNS_FROM"


class Entity(BaseModel):
    """
    Knowledge graph entity node
    
    Represents any node in the knowledge graph such as people,
    technologies, projects, concepts, etc.
    
    Example:
        >>> entity = Entity(
        ...     id="ent_neo4j_001",
        ...     name="Neo4j",
        ...     type=EntityType.TECHNOLOGY,
        ...     properties={"category": "database", "vendor": "Neo4j Inc."},
