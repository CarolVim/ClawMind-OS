"""
ClawMind v2 - Ollama Embedding Service
Vector embedding for semantic search using local Ollama.
"""
import logging
import httpx
from typing import List, Optional
from app.core.config import settings

logger = logging.getLogger(__name__)


class OllamaEmbeddingService:
    """
    Text embedding service using Ollama's nomic-embed-text model.
    
    Provides vector embeddings for semantic search:
    - Local embedding (no API costs)
    - Works with existing Ollama installation
    - Compatible with Neo4j vector search
    """
    
    def __init__(self):
        self.host = settings.OLLAMA_HOST
        self.model = settings.OLLAMA_EMBEDDING_MODEL
        self.timeout = settings.HTTP_TIMEOUT_TOTAL
        self._initialized = False
        
    def initialize(self):
        """Initialize the embedding service"""
        if self._initialized:
            return
            
        logger.info(f"Ollama Embedding Service initializing: model={self.model}, host={self.host}")
        self._initialized = True
        
    async def embed_text(self, text: str) -> Optional[List[float]]:
        """
        Generate embedding vector for a single text.
        
        Args:
            text: Input text to embed
            
        Returns:
            Embedding vector as list of floats, None on error
        """
        if not self._initialized:
            self.initialize()
            
        try:
            # Ensure correct URL format - handle trailing slash
            if self.host.endswith('/'):
                url = f"{self.host}api/embeddings"
            else:
                url = f"{self.host}/api/embeddings"
            
            # Disable HTTP/2 because Ollama has issues with it
            async with httpx.AsyncClient(timeout=self.timeout, http2=False) as client:
                response = await client.post(
                    url,
                    json={
                        "model": self.model,
                        "prompt": text
                    }
                )
                
                if response.status_code != 200:
                    logger.error(f"Embedding failed: status={response.status_code}, response={response.text[:100]}")
                    return None
                    
                data = response.json()
                embedding = data.get("embedding")
                
                if not embedding:
                    logger.error("No embedding in response")
                    return None
                    
                logger.debug(f"Generated embedding: dimension={len(embedding)}")
                return embedding
                
        except Exception as e:
            logger.error(f"Embedding request failed: {e}", exc_info=True)
            return None
            
    async def embed_batch(self, texts: List[str]) -> List[Optional[List[float]]]:
        """
        Generate embeddings for multiple texts in batch.
        
        Args:
            texts: List of input texts
            
        Returns:
            List of embedding vectors (None for failed requests)
        """
        results = []
        for text in texts:
            embedding = await self.embed_text(text)
            results.append(embedding)
        return results
        
    def get_embedding_dimension(self) -> int:
        """Get the expected embedding dimension"""
        if self.model == "nomic-embed-text:latest":
            return 768  # Nomic embedding dimension
        return 1536  # Default for OpenAI compatibility
        
    async def health_check(self) -> bool:
        """Check if Ollama embedding service is healthy"""
        try:
            embedding = await self.embed_text("test")
            return embedding is not None and len(embedding) > 0
        except Exception:
            return False
