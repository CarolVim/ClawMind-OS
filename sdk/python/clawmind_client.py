"""
ClawMind Python SDK - Official Client Library

Usage:
    from clawmind import ClawMindClient
    
    client = ClawMindClient(base_url="http://localhost:8000")
    
    # Ingest content
    result = client.ingest("My text content", source="my_app")
    
    # Query knowledge
    response = client.query("What do I know about Neo4j?")
"""

import httpx
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum


class IngestSource(str, Enum):
    """Supported content sources"""
    API = "api"
    WEBHOOK = "webhook"
    IMPORT = "import"
    AVATAR = "avatar"  # 黑咻分身来源


@dataclass
class IngestResponse:
    """Response from ingest operation"""
    id: str
    status: str
    message: str
    created_at: str


@dataclass
class QueryResult:
    """Single query result item"""
    id: str
    type: str
    content: str
    score: float
    metadata: Dict[str, Any]


@dataclass
class QueryResponse:
    """Response from query operation"""
    query: str
    answer: str
    results: List[QueryResult]
    took_ms: int


class ClawMindClient:
    """
    Official Python client for ClawMind Knowledge Graph API
    
    Provides simple interface for:
    - Content ingestion into knowledge graph
    - Semantic search and query
    - Entity and relation extraction
    
    Example:
        >>> client = ClawMindClient("http://localhost:8000")
        >>> client.ingest("Neo4j is a graph database", source="notes")
        >>> response = client.query("What databases do I know?")
    """
    
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        api_key: Optional[str] = None,
        timeout: float = 30.0
    ):
        """
        Initialize ClawMind client
        
        Args:
            base_url: ClawMind API base URL (default: http://localhost:8000)
            api_key: Optional API key for authentication
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        
        # Setup headers
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        if api_key:
            self.headers["Authorization"] = f"Bearer {api_key}"
    
    def _url(self, path: str) -> str:
        """Build full URL from path"""
        return f"{self.base_url}{path}"
    
    def ingest(
        self,
        content: str,
        source: str = "api",
        user_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> IngestResponse:
        """
        Ingest content into knowledge graph
        
        Args:
            content: Text content to ingest
            source: Source identifier (api, webhook, etc.)
            user_id: Optional user identifier
            metadata: Optional additional metadata
            
        Returns:
            IngestResponse with operation status
            
        Example:
            >>> result = client.ingest("Neo4j is a graph database", source="notes")
            >>> print(result.id, result.status)
        """
        payload = {
            "content": content,
            "source": source,
        }
        if user_id:
            payload["user_id"] = user_id
        if metadata:
            payload["metadata"] = metadata
        
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                self._url("/v1/ingest"),
                json=payload,
                headers=self.headers
            )
            response.raise_for_status()
            data = response.json()
            
        return IngestResponse(
            id=data["id"],
            status=data["status"],
            message=data["message"],
            created_at=data["created_at"]
        )
    
    def query(
        self,
        query: str,
        mode: str = "hybrid",
        user_id: Optional[str] = None,
        limit: int = 10
    ) -> QueryResponse:
        """
        Query knowledge graph
        
        Args:
            query: Natural language query string
            mode: Search mode (semantic, graph, hybrid)
            user_id: Optional user filter
            limit: Maximum results to return
            
        Returns:
            QueryResponse with answer and results
            
        Example:
            >>> response = client.query("What databases do I know?")
            >>> print(response.answer)
            >>> for r in response.results:
            ...     print(r.content, r.score)
        """
        params = {
            "q": query,
            "mode": mode,
            "limit": limit
        }
        if user_id:
            params["user_id"] = user_id
        
        with httpx.Client(timeout=self.timeout) as client:
            response = client.get(
                self._url("/v1/query"),
                params=params,
                headers=self.headers
            )
            response.raise_for_status()
            data = response.json()
        
        results = [
            QueryResult(
                id=r["id"],
                type=r["type"],
                content=r["content"],
                score=r["score"],
                metadata=r.get("metadata", {})
            )
            for r in data.get("results", [])
        ]
        
        return QueryResponse(
            query=data["query"],
            answer=data["answer"],
            results=results,
            took_ms=data["took_ms"]
        )
    
    def health(self) -> Dict[str, Any]:
        """
        Check API health status
        
        Returns:
            Health status dictionary
        """
        with httpx.Client(timeout=10.0) as client:
            response = client.get(
                self._url("/health"),
                headers=self.headers
            )
            response.raise_for_status()
            return response.json()


# Convenience function for quick testing
def quick_test():
    """Quick test function"""
    client = ClawMindClient()
    
    # Check health
    print("Checking health...")
    health = client.health()
    print(f"Status: {health.get('status')}")
    
    # Ingest test
    print("\nIngesting test content...")
    result = client.ingest(
        "Neo4j is a graph database that uses nodes and relationships",
        source="test"
    )
    print(f"Ingest ID: {result.id}")
    print(f"Status: {result.status}")
    
    # Query test
    print("\nQuerying knowledge...")
    response = client.query("What is Neo4j?")
    print(f"Answer: {response.answer}")
    print(f"Results: {len(response.results)}")


if __name__ == "__main__":
    quick_test()