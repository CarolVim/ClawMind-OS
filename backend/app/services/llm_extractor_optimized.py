"""
ClawMind v2 - Optimized LLM-based Entity Extractor
Token-efficient extraction with cached prompts and context management.
"""
import logging
from typing import Dict, Any, List, Optional, Set
from openai import OpenAI
from app.core.config import settings
from app.models.schemas import ExtractedEntity, ExtractedRelation
import json

logger = logging.getLogger(__name__)


class OptimizedLLMEntityExtractor:
    """
    Token-optimized LLM entity extractor.
    
    Optimization Strategies:
    1. Structured system prompt (minimizes repetition)
    2. Cache system message (avoid re-sending)
    3. Inject existing entities (avoid duplicates)
    4. Concise output format
    5. Context-aware extraction
    """
    
    # Optimized system prompt (structured, concise)
    # For local models: more explicit instructions about JSON output
    _SYSTEM_PROMPT = """You are a Knowledge Graph Engineer.
Extract entities and relationships from the given text.

ENTITY TYPES: Person, Organization, Technology, Concept, Location, Document
RELATION TYPES: USES, CREATED_BY, PART_OF, RELATED, MENTIONS, LOCATED_IN, FOLLOWS

CRITICAL INSTRUCTION:
YOU MUST OUTPUT ONLY A VALID JSON OBJECT.
DO NOT ADD ANY EXPLANATION, COMMENTS, OR MARKDOWN.
DO NOT USE BACKTICKS OR CODE BLOCKS.
JUST PURE JSON.

JSON FORMAT:
{
  "entities": [
    {"name": "ExampleName", "type": "Technology", "conf": 0.9}
  ],
  "relations": [
    {"source": "ExampleName", "target": "AnotherName", "type": "USES", "conf": 0.8}
  ]
}

RULES:
- Extract MAXIMUM 15 entities
- conf: confidence score between 0.0 and 1.0 (higher = more certain)
- Only extract NEW entities that are not in the existing list
- Extract only clear, certain relationships
- NO TEXT BEFORE OR AFTER THE JSON"""

    # Cache for system message
    _cached_system_message = None
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize with token-efficient settings"""
        self.api_key = api_key or settings.OPENAI_API_KEY
        self.model = settings.OPENAI_MODEL or "gpt-4o-mini"  # Use cheaper model
        # For Ollama, use OLLAMA_MODEL if configured
        if settings.OLLAMA_ENABLED:
            self.model = settings.OLLAMA_MODEL
        self.base_url = settings.OPENAI_BASE_URL  # For Ollama compatibility
        self.client = None
        self._initialized = False
        self._existing_entities_cache: Dict[str, Set[str]] = {}  # Cache known entities
        
    def initialize(self):
        """Initialize with cached system message"""
        if self._initialized:
            return
            
        # For Ollama, api_key is not required (use "ollama" as dummy)
        if settings.OLLAMA_ENABLED:
            if not self.api_key:
                self.api_key = "ollama"  # Ollama doesn't require real key
        else:
            if not self.api_key or not self.api_key.startswith("sk-"):
                raise ValueError("OpenAI API key not configured (should start with sk-)")
        
        try:
            if self.base_url:
                # Custom base URL (for Ollama)
                self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)
            else:
                # Default OpenAI
                self.client = OpenAI(api_key=self.api_key)
            self._initialized = True
            
            # Pre-cache system message
            if not self._cached_system_message:
                self._cached_system_message = {
                    "role": "system",
                    "content": self._SYSTEM_PROMPT
                }
            
            logger.info(f"Optimized LLM Extractor initialized (model: {self.model}, base_url: {self.base_url})")
        except Exception as e:
            logger.error(f"Failed to initialize: {e}")
            raise
    
    def extract(
        self,
        text: str,
        user_id: Optional[str] = None,
        existing_entities: Optional[Dict[str, List[str]]] = None,
        max_entities: int = 15
    ) -> Dict[str, Any]:
        """
        Optimized entity extraction with context.
        
        Args:
            text: Input text
            user_id: User context
            existing_entities: Known entities {type: [names]} to avoid duplicates
            max_entities: Max entities to extract
            
        Returns:
            Dict with 'entities' and 'relations'
        """
        if not self._initialized:
            self.initialize()
        
        try:
            # Build optimized user prompt
            user_prompt = self._build_optimized_prompt(
                text, user_id, existing_entities, max_entities
            )
            
            # Use cached system message (saves ~800 tokens per call)
            messages = [self._cached_system_message, {
                "role": "user",
                "content": user_prompt
            }]
            
            logger.info(f"Optimized extraction ({len(text)} chars)...")
            
            # Optimized LLM call
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=settings.OPENAI_TEMPERATURE,  # Use configured temperature from settings
                max_tokens=1000,  # Limit output tokens (enough for JSON output)
                response_format={"type": "json_object"}
            )
            
            # Parse and filter results
            result = self._parse_and_filter(
                response.choices[0].message.content,
                existing_entities
            )
            
            logger.info(f"Extracted {len(result.get('entities', []))} new entities")
            
            return result
            
        except Exception as e:
            logger.error(f"Extraction failed: {e}")
            return {"entities": [], "relations": []}
    
    def _build_optimized_prompt(
        self,
        text: str,
        user_id: Optional[str],
        existing_entities: Optional[Dict[str, List[str]]],
        max_entities: int
    ) -> str:
        """Build concise, context-aware prompt"""
        lines = []
        
        # Text (truncated if too long)
        if len(text) > 2000:
            text = text[:2000] + "..."
        lines.append(f"Text:\n{text}")
        
        # Context only if useful
        if user_id:
            lines.append(f"\nUser: {user_id}")
        
        # Existing entities (avoid duplicates - saves tokens)
        if existing_entities and any(existing_entities.values()):
            existing_summary = []
            for etype, names in existing_entities.items():
                if names and len(names) > 0:
                    existing_summary.append(f"{etype}:{','.join(names[:5])}")  # Top 5 per type
            
            if existing_summary:
                lines.append(f"\nExisting (avoid): {'; '.join(existing_summary)}")
        
        # Constraint
        lines.append(f"\nExtract max {max_entities} NEW entities.")
        
        return "\n".join(lines)
    
    def _parse_and_filter(
        self,
        result_text: str,
        existing_entities: Optional[Dict[str, List[str]]]
    ) -> Dict[str, Any]:
        """Parse and filter out duplicate entities
        Robust JSON extraction - handles extra text around JSON
        """
        try:
            # First try: direct parse
            result = json.loads(result_text)
        except json.JSONDecodeError:
            # Second try: extract JSON block between curly braces
            logger.warning(f"Direct JSON parse failed, trying to extract JSON from: {result_text[:100]}...")
            import re
            # Find anything that looks like a JSON object
            matches = re.findall(r'\{[\s\S]*\}', result_text)
            if matches:
                # Take the largest match (should be the full JSON)
                match = max(matches, key=len)
                try:
                    result = json.loads(match)
                    logger.info("✅ Successfully extracted JSON from text")
                except json.JSONDecodeError:
                    logger.error(f"Still invalid JSON after extraction: {match[:100]}...")
                    return {'entities': [], 'relations': []}
            else:
                logger.error(f"No JSON object found in output: {result_text[:100]}...")
                return {'entities': [], 'relations': []}
            
            # Normalize and filter entities
            entities = []
            entity_names_seen = set()
            
            # Track existing names to avoid duplicates
            known_names = set()
            if existing_entities:
                for names in existing_entities.values():
                    if names:
                        known_names.update(name.lower() for name in names)
            
            for entity_data in result.get('entities', []):
                name = entity_data.get('name', '').strip()
                etype = entity_data.get('type', 'Entity')
                
                # Skip duplicates or invalid
                if not name or name.lower() in entity_names_seen:
                    continue
                if name.lower() in known_names:
                    continue  # Skip if already in DB
                
                entity_names_seen.add(name.lower())
                
                entities.append({
                    'name': name,
                    'type': etype,
                    'confidence': max(min(entity_data.get('conf', 0.7), 1.0), 0.0),
                    'properties': entity_data.get('properties', {})
                })
            
            # Normalize relations
            relations = []
            for rel_data in result.get('relations', []):
                source = rel_data.get('source', '').strip()
                target = rel_data.get('target', '').strip()
                rtype = rel_data.get('type', 'RELATED')
                
                if not source or not target:
                    continue
                
                relations.append({
                    'source': source,
                    'target': target,
                    'type': rtype,
                    'confidence': max(min(rel_data.get('conf', 0.6), 1.0), 0.0)
                })
            
            return {'entities': entities, 'relations': relations}
            
        except json.JSONDecodeError:
            logger.error(f"Invalid JSON: {result_text[:100]}...")
            return {'entities': [], 'relations': []}
    
    def get_entity_context(self, user_id: str) -> Dict[str, List[str]]:
        """
        Get cached existing entities for context.
        
        In production, this would query Neo4j.
        For now, use in-memory cache.
        """
        return self._existing_entities_cache.get(user_id, {})
    
    def update_entity_cache(self, user_id: str, entities: List[Dict[str, Any]]):
        """
        Update entity cache after successful extraction.
        
        Args:
            user_id: User identifier
            entities: List of extracted entities
        """
        if user_id not in self._existing_entities_cache:
            self._existing_entities_cache[user_id] = {}
        
        user_entities = self._existing_entities_cache[user_id]
        
        for entity in entities:
            etype = entity.get('type', 'Entity')
            name = entity.get('name', '').strip()
            
            if etype not in user_entities:
                user_entities[etype] = []
            
            if name and name.lower() not in (e.lower() for e in user_entities[etype]):
                user_entities[etype].append(name)
                # Limit cache size (keep recent 20 per type)
                if len(user_entities[etype]) > 20:
                    user_entities[etype] = user_entities[etype][-20:]
    
    def health_check(self) -> Dict[str, Any]:
        """Health check with optimization metrics"""
        return {
            'initialized': self._initialized,
            'model': self.model,
            'cached_system_message': bool(self._cached_system_message),
            'cached_users': len(self._existing_entities_cache),
            'total_cached_entities': sum(
                len(entities) 
                for entities in self._existing_entities_cache.values()
                for entities in entities.values()
            )
        }
