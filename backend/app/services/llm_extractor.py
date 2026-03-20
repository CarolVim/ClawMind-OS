"""
ClawMind v2 - LLM-based Entity Extractor
Uses OpenAI GPT-4 to extract entities and relationships from text.
"""
import logging
from typing import Dict, Any, List, Optional
from openai import OpenAI
from app.core.config import settings
from app.models.schemas import ExtractedEntity, ExtractedRelation

logger = logging.getLogger(__name__)


class LLMEntityExtractor:
    """
    Extract entities and relationships from text using LLM.
    
    This service uses OpenAI GPT-4 to:
    1. Identify named entities (people, places, organizations, concepts)
    2. Extract relationships between entities
    3. Categorize entities by type
    4. Determine entity importance/confidence
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize the LLM extractor with OpenAI API"""
        self.api_key = api_key or settings.OPENAI_API_KEY
        self.model = settings.OPENAI_MODEL or "gpt-4-turbo-preview"
        self.client = None
        self._initialized = False
        
        if not self.api_key or self.api_key.startswith("sk-"):
            logger.warning(f"OpenAI API key not configured: {self.api_key[:10] if self.api_key else 'None'}...")
    
    def initialize(self):
        """Initialize the OpenAI client"""
        if self._initialized:
            return
            
        if not self.api_key:
            raise ValueError("OpenAI API key not configured. Set OPENAI_API_KEY in .env")
        
        try:
            self.client = OpenAI(api_key=self.api_key)
            self._initialized = True
            logger.info(f"LLM Entity Extractor initialized with model: {self.model}")
        except Exception as e:
            logger.error(f"Failed to initialize OpenAI client: {e}")
            raise
    
    def extract(
        self,
        text: str,
        user_id: Optional[str] = None,
        max_entities: int = 20
    ) -> Dict[str, Any]:
        """
        Extract entities and relationships from text.
        
        Args:
            text: The input text to analyze
            user_id: Optional user context
            max_entities: Maximum number of entities to extract
            
        Returns:
            Dictionary with 'entities' and 'relations'
        """
        if not self._initialized:
            self.initialize()
        
        try:
            # Build the extraction prompt
            prompt = self._build_extraction_prompt(text, user_id, max_entities)
            
            # Call LLM
            logger.info(f"Extracting entities from text ({len(text)} chars)...")
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self._get_system_prompt()},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,  # Lower temperature for more consistent extraction
                response_format={"type": "json_object"}
            )
            
            # Parse response
            result_text = response.choices[0].message.content
            result = self._parse_extraction_result(result_text)
            
            logger.info(f"Extracted {len(result.get('entities', []))} entities and {len(result.get('relations', []))} relations")
            
            return result
            
        except Exception as e:
            logger.error(f"LLM extraction failed: {e}", exc_info=True)
            # Fallback to empty result
            return {"entities": [], "relations": []}
    
    def _get_system_prompt(self) -> str:
        """Get the system prompt for entity extraction"""
        return """You are an expert knowledge graph engineer. Your task is to extract entities and relationships from text.

Key Guidelines:
1. Extract meaningful entities (people, organizations, technologies, concepts, locations)
2. Identify relationships between entities
3. Be precise but comprehensive
4. Return results in JSON format only

Entity Types to Use:
- Person: People mentioned by name
- Organization: Companies, teams, groups
- Technology: Software, frameworks, tools, languages
- Concept: Ideas, theories, methodologies
- Location: Physical or virtual locations
- Document: Documents, files, articles

Relation Types to Use:
- USES: When someone uses a technology
- CREATED_BY: When something was created by someone
- PART_OF: When something is part of a larger whole
- RELATED_TO: General relationship
- MENTIONS: When text mentions an entity
- LOCATED_IN: When something is located somewhere
- FOLLOWS: Sequential relationship

Output Format:
{
  "entities": [
    {
      "name": "entity name",
      "type": "Person|Organization|Technology|Concept|Location|Document",
      "description": "brief description",
      "confidence": 0.0-1.0,
      "properties": {}
    }
  ],
  "relations": [
    {
      "source": "entity name",
      "target": "entity name",
      "type": "USES|CREATED_BY|PART_OF|RELATED_TO|MENTSIONS|LOCATED_IN|FOLLOWS",
      "description": "brief description",
      "confidence": 0.0-1.0
    }
  ]
}"""
    
    def _build_extraction_prompt(
        self,
        text: str,
        user_id: Optional[str],
        max_entities: int
    ) -> str:
        """Build the user prompt for extraction"""
        prompt = f"""Extract entities and relationships from the following text.

Text:
"{text}"

Requirements:
- Extract at most {max_entities} entities
- Focus on important and relevant entities
- Identify clear relationships
- Assign confidence scores (0.0-1.0) based on certainty
"""
        
        if user_id:
            prompt += f"\nUser Context: The text was written or spoken by user ID: {user_id}\n"
        
        prompt += "\nReturn the result in JSON format with 'entities' and 'relations' arrays."
        
        return prompt
    
    def _parse_extraction_result(self, result_text: str) -> Dict[str, Any]:
        """Parse the LLM extraction result"""
        try:
            import json
            result = json.loads(result_text)
            
            # Validate structure
            if 'entities' not in result:
                result['entities'] = []
            if 'relations' not in result:
                result['relations'] = []
            
            # Validate entities
            validated_entities = []
            for entity in result['entities'][:20]:  # Limit to 20
                if 'name' in entity and entity['name'].strip():
                    validated_entity = {
                        'name': entity['name'].strip(),
                        'type': entity.get('type', 'Entity'),
                        'description': entity.get('description', ''),
                        'confidence': min(max(entity.get('confidence', 0.7), 1.0), 0.0),
                        'properties': entity.get('properties', {})
                    }
                    validated_entities.append(validated_entity)
            
            # Validate relations
            validated_relations = []
            for rel in result['relations'][:30]:  # Limit to 30 relations
                if 'source' in rel and 'target' in rel:
                    validated_relation = {
                        'source': rel['source'].strip(),
                        'target': rel['target'].strip(),
                        'type': rel.get('type', 'RELATED_TO'),
                        'description': rel.get('description', ''),
                        'confidence': min(max(rel.get('confidence', 0.6), 1.0), 0.0)
                    }
                    validated_relations.append(validated_relation)
            
            return {
                'entities': validated_entities,
                'relations': validated_relations
            }
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            logger.debug(f"Response text: {result_text[:500]}...")
            return {'entities': [], 'relations': []}
        except Exception as e:
            logger.error(f"Error parsing extraction result: {e}")
            return {'entities': [], 'relations': []}
    
    def health_check(self) -> Dict[str, Any]:
        """Health check for LLM extractor"""
        status = {
            'initialized': self._initialized,
            'model': self.model,
            'api_key_configured': bool(self.api_key and not self.api_key.startswith('sk-'))
        }
        
        if self._initialized:
            try:
                # Simple test call
                self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": "Hi"}],
                    max_tokens=1
                )
                status['api_reachable'] = True
                status['overall'] = 'healthy'
            except Exception as e:
                status['api_reachable'] = False
                status['error'] = str(e)
                status['overall'] = 'unhealthy'
        else:
            status['api_reachable'] = False
            status['overall'] = 'uninitialized'
        
        return status
