#!/usr/bin/env python3
"""Test Ollama Embedding connection"""

import asyncio
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from app.services.ollama_embedding import OllamaEmbeddingService
from app.core.config import settings

async def test_embedding():
    print("Testing Ollama Embedding Service...")
    print(f"Host: {settings.OLLAMA_HOST}")
    print(f"Model: {settings.OLLAMA_EMBEDDING_MODEL}")
    
    service = OllamaEmbeddingService()
    service.initialize()
    
    print("\nRunning health check...")
    healthy = await service.health_check()
    print(f"Health check: {'✅ OK' if healthy else '❌ FAILED'}")
    
    if healthy:
        print("\nTesting embedding generation...")
        embedding = await service.embed_text("Hello ClawMind!")
        if embedding:
            print(f"✅ Embedding generated successfully! dimension={len(embedding)}")
            print(f"First 5 values: {embedding[:5]}")
        else:
            print("❌ Failed to generate embedding")
    else:
        print("\n❌ Service not healthy")
        
        # Try manual curl
        print("\nTrying manual curl test...")
        import subprocess
        result = subprocess.run([
            'curl', '-s', f"{settings.OLLAMA_HOST}/api/embeddings",
            '-d', '{"model": "nomic-embed-text:latest", "prompt": "test"}'
        ], capture_output=True, text=True)
        print(f"Curl exit code: {result.returncode}")
        if result.stdout:
            print(f"Curl output (first 200 chars): {result.stdout[:200]}...")

if __name__ == "__main__":
    asyncio.run(test_embedding())
