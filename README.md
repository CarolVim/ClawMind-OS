# 🧠 ClawMind v2

> **Local-first AI Knowledge Graph Engine for AI Agents**  
> Completely local deployment with Ollama + qwen3:4b + Neo4j • Privacy-first • Automatic entity & relation extraction • Performance optimized

[![Docker Compose](https://img.shields.io/badge/Docker-Ready-blue.svg)](https://www.docker.com/)
[![Ollama](https://img.shields.io/badge/Ollama-Supported-green.svg)](https://ollama.com/)
[![Neo4j](https://img.shields.io/badge/Neo4j-GraphDB-blue.svg)](https://neo4j.com/)

---

## ✨ Features

- 🎯 **Automatic Entity & Relation Extraction** from natural text
- ⚡ **Three-layer Performance Optimization**:
  - Prompt caching (save 91% tokens)
  - Entity context caching (avoid duplicates)
  - Algorithm optimization O(n²) → O(n log n)
- 🏠 **100% Local-first** - works completely offline with Ollama
- 🤖 **Supports both local Ollama and cloud OpenAI**
- 📊 **Structured Knowledge Graph** - stored in Neo4j
- 🔍 **(Upcoming) Semantic vector search** with nomic-embed-text
- 🔒 **Privacy-first** - your data never leaves your machine

---

## 📋 Prerequisites

### Hardware
- **Memory**: ≥ 8GB free RAM (qwen3:4b Q4 ~2.5GB, Neo4j ~2-3GB)
- **Storage**: ≥ 5GB free disk space
- **CPU**: Modern x86_64 / Apple Silicon both supported

### Software
- Docker + docker-compose
- Ollama (running locally)
- Pull required models:
```bash
ollama pull qwen3:4b
ollama pull nomic-embed-text:latest
```

---

## 🚀 Deployment

### 1️⃣ Clone the project
```bash
git clone https://github.com/CarolVim/ClawMind-v2.git
cd ClawMind-v2
```

### 2️⃣ Configure environment
```bash
cp .env.example .env
# Edit .env according to your needs
```

### Configuration Options `.env`:

```env
# ==========================================
# Ollama Local Mode (recommended)
# ==========================================
OLLAMA_ENABLED=true
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=qwen3:4b
OLLAMA_EMBEDDING_MODEL=nomic-embed-text:latest
OPENAI_BASE_URL=http://localhost:11434/v1
OPENAI_API_KEY=ollama          # keep this for Ollama

# ==========================================
# OpenAI Cloud Mode (alternative)
# ==========================================
# OLLAMA_ENABLED=false
# OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx
# OPENAI_MODEL=gpt-4o-mini
# OPENAI_EMBEDDING_MODEL=text-embedding-3-small
# OPENAI_BASE_URL=

# ==========================================
# Neo4j Configuration
# ==========================================
NEO4J_URI=bolt://neo4j:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=clawmind123
NEO4J_DATABASE=neo4j
```

### 3️⃣ Start services
```bash
cd docker
docker-compose up -d
```

### 4️⃣ Verify health
```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "healthy",
  "version": "2.0.0",
  "components": {
    "neo4j": {
      "status": "connected",
      "database": "neo4j"
    }
  },
  "initialized": true
}
```

---

## 🎯 API Usage

### 1️⃣ Ingest content - `POST /ingest`

Ingest text into knowledge graph, automatically extract entities and relations.

**Example:**
```bash
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "content": "ClawMind is a knowledge graph engine for AI agents that uses Neo4j database running on Docker. It was created by Carol to work with OpenClaw.",
    "source": "api",
    "user_id": "carol-demo"
  }'
```

**Response:**
```json
{
  "id": "ing_abc123xyz",
  "status": "completed",
  "message": "Successfully ingested content with 5 entities",
  "created_at": "2026-03-20T16:08:41.561693"
}
```

**Parameters:**

| Parameter | Required | Description |
|-----------|----------|-------------|
| `content` | ✅ | Text content to ingest |
| `source` | ✅ | Source: `openclaw` \| `api` \| `webhook` \| `import` |
| `user_id` | ⭕ | User ID for isolating knowledge per user |
| `session_id` | ⭕ | Session ID |
| `timestamp` | ⭕ | Timestamp, auto-generated if missing |

### 2️⃣ Health Check - `GET /health`
```bash
curl http://localhost:8000/health
```

### 3️⃣ Check Ingest Status - `GET /ingest/{ingest_id}/status`
```bash
curl http://localhost:8000/ingest/<ingest_id>/status
```

---

## 📊 Data Schema

### Node Labels

| Label | Description |
|-------|-------------|
| `Memory` | Original memory/document node, stores full text |
| `User` | User node |
| `Entity` | Generic entity |
| `Technology` | Technology/product |
| `Person` | Person |
| `Org` | Organization |
| `Concept` | Concept/idea |
| `Location` | Location |
| `Document` | Document |

### Relation Types

| Type | Description |
|------|-------------|
| `CREATED` | User → Memory |
| `MENTIONS` | Memory → Entity |
| `USES` | Entity → Entity |
| `CREATED_BY` | Entity → Person/Org |
| `PART_OF` | Entity → Entity |
| `RELATED_TO` | Entity ↔ Entity |
| `LOCATED_IN` | Entity → Location |
| `FOLLOWS` | Entity → Entity (sequential relation) |

---

## 💡 Example Workflow

### Input text
```
ClawMind is a knowledge graph engine for AI agents that uses Neo4j database running on Docker.
```

### Auto extraction

**Entities:**
1. `ClawMind` - Technology
2. `Neo4j` - Technology
3. `Docker` - Technology
4. `AI agents` - Concept

**Relations:**
1. `ClawMind` → `USES` → `Neo4j`
2. `ClawMind` → `PART_OF` → `AI agents`
3. `Neo4j` → `RUNS_ON` → `Docker`

### Storage
- All nodes created in Neo4j
- All relations created as graph edges
- Entities cached to avoid duplicate extraction

---

## 📈 Performance Expectations

| Metric | Ollama qwen3:4b | Target |
|--------|------------------|--------|
| Average processing | ~40ms - 80ms | < 50ms ✓ |
| Token saving | ~92% | ≥ 90% ✓ |
| Cache hit rate | Increases with usage | Target 70% |

> 💡 First call is slower because of LLM loading, after cache hits it's much faster!

---

## 🛠️ Development

### Hot reload
Since docker-compose mounts source code:
```yaml
volumes:
  - ../backend/app:/app/app:ro
```

After modifying code, just restart container:
```bash
docker restart clawmind-api
```

### View logs
```bash
# Follow live logs
docker logs -f clawmind-api

# See performance logs
docker logs clawmind-api | grep "\[PERF\]"
```

Example performance output:
```
[PERF] Preprocess took 0.05ms
[PERF] LLM extraction took 0.17ms
[PERF] Neo4j persist took 63.09ms
[PERF] Total ingest took 65.25ms
```

---

## ❓ FAQ

### Q: `OLLAMA_ENABLED=true` but `use_llm` is still false?
**A:** Check if `.env` is in project root and docker-compose loaded it correctly:
```bash
docker exec clawmind-api env | grep OLLAMA_ENABLED
```

### Q: Container started but health check says Neo4j disconnected?
**A:** Neo4j first startup takes time, wait 30 seconds and try again. If still not working:
```bash
docker restart clawmind-neo4j && sleep 20 && docker restart clawmind-api
```

### Q: LLM extracts few entities?
**A:** qwen3:4b is a small model. Try `qwen3:7b` or `qwen3:14b` for better quality by changing `OLLAMA_MODEL` in `.env` and restart.

### Q: How to rebuild from scratch?
```bash
cd docker
docker-compose down -v  # WARNING: this deletes all data!
docker-compose up -d
```

### Q: How to stop services?
```bash
cd docker
docker-compose down
```

---

## 🎯 Typical Use Cases

### 1️⃣ **AI Agent Long-term Memory**
> Remember what you've talked about, build personal knowledge graph, recall relevant knowledge during conversation.

### 2️⃣ **Personal Knowledge Base**
> Automatic extract concepts and relations from your notes/articles, build personal wiki.

### 3️⃣ **Meeting Notes Structuring**
> Convert transcript → automatically extract topics, decisions, assignees → build graph.

### 4️⃣ **Private Local Notes**
> 100% local, no data leaves your machine. Good for private sensitive notes.

### 5️⃣ **Multi-agent Collaboration**
> Multiple agents extract knowledge independently, share in common knowledge graph.

---

## 🗺️ Roadmap

| Stage | Tasks | Status |
|-------|-------|--------|
| Week 1-3 | Architecture & Performance Optimization | ✅ Done |
| Week 4-5 | LLM Entity Extraction + Relation Extraction | ✅ Done |
| Week 6-7 | Vector Embeddings + Semantic Search | ⏳ In Progress |
| Week 8-10 | OpenClaw Skill Integration | ⏳ TODO |

---

## 🔒 Privacy

- When using **Ollama local mode**, **100% data stays on your machine**
- No outbound calls to third-party services
- Perfect for private/secret notes

---

## 🤝 Contributing

Issues and pull requests are welcome!

---

## 📄 License

MIT License - see LICENSE file for details

---

**Built with ❤️ for the OpenClaw community**
