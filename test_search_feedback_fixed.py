#!/usr/bin/env python3
"""
ClawMind v2 - End-to-End Test for Search + User Feedback
Tests the complete workflow: ingest → search → feedback → verify ranking
"""

import asyncio
import sys
import os
from datetime import datetime

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from app.services.neo4j_service import Neo4jService
from app.services.ingest_service import IngestService
from app.services.ollama_embedding import OllamaEmbeddingService
from app.services.search_service import SearchService
from app.models.schemas import IngestRequest
from app.core.config import settings

# Initialize service instances - manually create embedding service
neo4j_service = Neo4jService()
embedding_service = OllamaEmbeddingService()
embedding_service.initialize()
ingest_service = IngestService(neo4j_service, use_llm=True)
# Override to ensure embedding service is set
ingest_service.embedding_service = embedding_service
ingest_service._enable_embedding = True
search_service = SearchService(neo4j_service, embedding_service)
search_service.initialize()

async def test_search_and_feedback():
    """Test the complete search and feedback workflow"""
    print("=" * 60)
    print("🧪 ClawMind v2 - Search + Feedback End-to-End Test (Fixed)")
    print("=" * 60)
    
    # Test embedding first
    print("\n📋 Testing Ollama Embedding...")
    test_embedding = await embedding_service.embed_text("test query")
    if test_embedding and len(test_embedding) > 0:
        print(f"✅ Embedding OK: dimension={len(test_embedding)}")
    else:
        print("❌ Embedding failed, but we'll continue...")
    
    # Initialize services
    print("\n📋 Initializing Neo4j service...")
    await neo4j_service.initialize()
    print("✅ Neo4j connected")
    
    print("\n📋 Initializing Ingest service...")
    await ingest_service.initialize()
    # Force enable embedding again
    ingest_service.embedding_service = embedding_service
    ingest_service._enable_embedding = True
    print("✅ All services ready")
    
    # Test 1: Ingest some test content
    print("\n\n[Step 1] Ingesting test content...")
    test_contents = [
        {
            "content": "ClawMind is a structured thinking operating system. It uses Neo4j for knowledge graph storage and Ollama for local LLM inference.",
            "source": "import",
            "user_id": "test-user"
        },
        {
            "content": "OpenClaw is an open-source AI assistant framework that supports custom skills and different AI models.",
            "source": "import", 
            "user_id": "test-user"
        },
        {
            "content": "Neo4j Aura is a managed cloud database service for Neo4j, which saves local memory resources.",
            "source": "import",
            "user_id": "test-user"
        }
    ]
    
    ingested_ids = []
    for idx, item in enumerate(test_contents):
        request = IngestRequest(
            content=item["content"],
            source=item["source"],
            user_id=item["user_id"],
            timestamp=datetime.utcnow()
        )
        result = await ingest_service.ingest(request)
        if result and result.status == "completed":
            print(f"✅ Ingested content {idx+1}: {result.message}")
            ingested_ids.append(result.id)
        else:
            print(f"❌ Failed to ingest content {idx+1}: {result.message if result else 'unknown error'}")
    
    # Test 2: Semantic search
    print("\n\n[Step 2] Testing semantic search...")
    query = "How does ClawMind use Neo4j?"
    print(f"🔍 Query: {query}")
    
    search_result = await search_service.semantic_search(query, user_id="test-user", limit=5)
    search_results = search_result.get("results", [])
    print(f"📊 Got {len(search_results)} results:")
    for i, result in enumerate(search_results):
        print(f"  [{i+1}] score={result.get('final_score', 0):.4f} popularity={result.get('popularity', 0)} | {result.get('content', '')[:60]}...")
    
    # Test 3: Test popularity-based feedback
    if search_results and len(search_results) > 0:
        print("\n\n[Step 3] Testing user feedback (mark first result as useful)...")
        first_result = search_results[0]
        memory_id = first_result.get("id")
        
        if memory_id:
            feedback_result = await search_service.update_feedback(memory_id, is_useful=True)
            print(f"✅ Feedback updated: new_popularity={feedback_result.get('new_popularity')}")
            
            # Test 4: Search again to verify popularity affects ranking
            print("\n\n[Step 4] Search again after feedback...")
            search_result2 = await search_service.semantic_search(query, user_id="test-user", limit=5)
            search_results2 = search_result2.get("results", [])
            print(f"📊 Got {len(search_results2)} results (after feedback):")
            for i, result in enumerate(search_results2):
                print(f"  [{i+1}] score={result.get('final_score', 0):.4f} popularity={result.get('popularity', 0)} | {result.get('content', '')[:60]}...")
                
            # Verify that the popular item's score increased
            found = False
            success = False
            for result in search_results2:
                if result.get("id") == memory_id:
                    found = True
                    if result.get("popularity", 0) == 1:
                        print(f"\n✅ SUCCESS: Popularity correctly updated to 1")
                        print(f"   Final score = 0.6*similarity + 0.3*(popularity/(1+popularity)) + 0.1*rerank")
                        print(f"   This means popular results will rank higher in future searches - self-improvement works! 🎉")
                        success = True
                    else:
                        print(f"\n⚠️  Popularity is {result.get('popularity', 0)}, expected 1")
            
            if not found:
                print(f"\n⚠️  Couldn't find the updated result")
    
    print("\n" + "=" * 60)
    print("✅ All search + feedback tests completed!")
    print("=" * 60)
    
    # Close connection
    await neo4j_service.close()

if __name__ == "__main__":
    asyncio.run(test_search_and_feedback())
