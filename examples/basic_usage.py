"""
ClawMind Basic Usage Example

This example demonstrates the core functionality of ClawMind:
1. Connecting to the API
2. Ingesting content into knowledge graph
3. Querying knowledge

Prerequisites:
    pip install httpx
    # Or: pip install clawmind-sdk (when published)

Usage:
    python basic_usage.py
"""

import sys
import os

# Add parent directory to path for demo purposes
# In production, you would: from clawmind import ClawMindClient
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'sdk', 'python'))

from clawmind_client import ClawMindClient, IngestSource


def demo_health_check():
    """Demo 1: Check API health"""
    print("=" * 50)
    print("Demo 1: Health Check")
    print("=" * 50)
    
    client = ClawMindClient(base_url="http://localhost:8000")
    
    try:
        health = client.health()
        print(f"✅ API Status: {health.get('status')}")
        print(f"   Version: {health.get('version')}")
        print(f"   Initialized: {health.get('initialized')}")
        return True
    except Exception as e:
        print(f"❌ Health check failed: {e}")
        print("   Make sure ClawMind API is running:")
        print("   cd ~/Projects/clawmind-v2 && docker-compose up")
        return False


def demo_ingest_knowledge():
    """Demo 2: Ingest knowledge into graph"""
    print("\n" + "=" * 50)
    print("Demo 2: Ingest Knowledge")
    print("=" * 50)
    
    client = ClawMindClient(base_url="http://localhost:8000")
    
    # Sample content about technology
    contents = [
        "Neo4j is a graph database that uses nodes and relationships to store and query connected data.",
        "Redis is an in-memory data structure store used as a database, cache, and message broker.",
        "FastAPI is a modern, fast web framework for building APIs with Python based on standard type hints.",
        "ClawMind is a real-time knowledge graph engine for AI agents to store and retrieve memories.",
    ]
    
    results = []
    for i, content in enumerate(contents, 1):
        try:
            result = client.ingest(
                content=content,
                source=IngestSource.API,
                user_id="demo_user",
                metadata={"demo_id": f"demo_{i}", "category": "technology"}
            )
            results.append(result)
            print(f"✅ [{i}/{len(contents)}] Ingested: {result.id[:8]}...")
            print(f"   Status: {result.status}")
        except Exception as e:
            print(f"❌ [{i}/{len(contents)}] Failed: {e}")
    
    print(f"\n📊 Summary: {len(results)}/{len(contents)} items ingested")
    return results


def demo_query_knowledge():
    """Demo 3: Query knowledge graph"""
    print("\n" + "=" * 50)
    print("Demo 3: Query Knowledge")
    print("=" * 50)
    
    client = ClawMindClient(base_url="http://localhost:8000")
    
    # Sample queries
    queries = [
        "What is Neo4j?",
        "Tell me about ClawMind",
        "What databases do I know?",
        "Explain Redis",
    ]
    
    for query in queries:
        print(f"\n📝 Query: \"{query}\"")
        try:
            response = client.query(
                query=query,
                mode="hybrid",
                user_id="demo_user",
                limit=3
            )
            print(f"   Answer: {response.answer}")
            print(f"   Results: {len(response.results)} items")
            print(f"   Time: {response.took_ms}ms")
            
            # Show top result
            if response.results:
                top = response.results[0]
                print(f"   Top result: {top.content[:60]}...")
        except Exception as e:
            print(f"   ❌ Error: {e}")


def main():
    """Main demo entry point"""
    print("\n" + "=" * 60)
    print("  🧠 ClawMind Python SDK - Basic Usage Demo")
    print("  Real-time Knowledge Graph for AI Agents")
    print("=" * 60 + "\n")
    
    # Demo 1: Health check
    if not demo_health_check():
        print("\n❌ Please start ClawMind API first:")
        print("   cd ~/Projects/clawmind-v2/docker")
        print("   docker-compose up -d")
        return 1
    
    # Demo 2: Ingest knowledge
    results = demo_ingest_knowledge()
    
    # Demo 3: Query knowledge
    demo_query_knowledge()
    
    # Summary
    print("\n" + "=" * 60)
    print("  ✅ Demo completed!")
    print(f"  📊 Ingested: {len(results)} knowledge items")
    print("=" * 60 + "\n")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
