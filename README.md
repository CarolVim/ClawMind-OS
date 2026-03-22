<<<<<<< HEAD
# 🧠 ClawMind v2

> **Local-first AI Knowledge Graph Engine for AI Agents**  
> Completely local deployment with Ollama + qwen3:4b + Neo4j • Privacy-first • Automatic entity & relation extraction • Performance optimized

[![Docker Compose](https://img.shields.io/badge/Docker-Ready-blue.svg)](https://www.docker.com/)
[![Ollama](https://img.shields.io/badge/Ollama-Supported-green.svg)](https://ollama.com/)
[![Neo4j](https://img.shields.io/badge/Neo4j-GraphDB-blue.svg)](https://neo4j.com/)
=======
# ClawMind v2 🧠

> **Your Second Brain — Turn Every Conversation into Accumulable Knowledge**

ClawMind is a **pluggable, real-time knowledge graph service** designed for AI agents. It transforms raw conversations into structured knowledge that can be queried, reasoned about, and retrieved.
>>>>>>> af26c1c (Initial commit: ClawMind v2 Phase 2 progress - LLM entity extraction + semantic search with Ollama)

---

## ✨ Features

<<<<<<< HEAD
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
=======
- 🔌 **Pluggable Architecture** — HTTP API, works with any agent framework
- 🚀 **Real-time Ingestion** — Event-driven, no cron jobs
- 🧩 **Auto Entity Extraction** — LLM-powered NLP pipeline
- 🕸️ **Knowledge Graph** — Neo4j for relationship modeling
- 🔍 **Semantic Search** — Vector + graph hybrid queries
- 📦 **Docker-First** — One command to start

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    OpenClaw / Any Agent                     │
│  ┌───────────────┐    ┌───────────────┐    ┌──────────┐  │
│  │  Conversation │───→│  ClawMind SDK │───→│  HTTP API │   │
│  └───────────────┘    │  (Optional)   │    └──────────┘  │
└───────────────────────┴───────────────┴─────────────────────┘
                           │
                           ▼
              ┌──────────────────────────────┐
              │      ClawMind Service        │
              │  ┌────────────────────────┐   │
              │  │   FastAPI Gateway    │   │
              │  └──────────┬───────────┘   │
              │             │               │
              │  ┌──────────┼──────────┐    │
              │  │ Ingest   │  Query   │    │
              │  │ Service  │  Service │    │
              │  └────┬─────┴────┬───┘    │
              │       │          │         │
              │  ┌────┴──────────┴────┐    │
              │  │   Neo4j Graph DB     │    │
              │  └────────────────────┘    │
              └──────────────────────────────┘
>>>>>>> af26c1c (Initial commit: ClawMind v2 Phase 2 progress - LLM entity extraction + semantic search with Ollama)
```

---

<<<<<<< HEAD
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
=======
## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Docker & Docker Compose
- OpenAI API Key (for entity extraction)

### 1. Clone & Setup

```bash
# Clone repository
git clone https://github.com/yourusername/clawmind-v2.git
cd clawmind-v2

# Create environment file
cp backend/.env.example backend/.env

# Edit .env with your settings
vim backend/.env
```

### 2. Start with Docker Compose

```bash
# Start all services (Neo4j + API)
docker-compose -f docker/docker-compose.yml up -d

# Check logs
docker-compose -f docker/docker-compose.yml logs -f

# Verify services
curl http://localhost:8000/health
```

### 3. Test the API

```bash
# Ingest some content
curl -X POST http://localhost:8000/v1/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "content": "I am using Neo4j to build a knowledge graph for my ClawMind project",
    "source": "api",
    "user_id": "chanchen"
  }'

# Query the knowledge graph
curl "http://localhost:8000/v1/query?q=Neo4j"

# Open Neo4j Browser
open http://localhost:7474
# User: neo4j, Password: clawmind123 (from .env)
>>>>>>> af26c1c (Initial commit: ClawMind v2 Phase 2 progress - LLM entity extraction + semantic search with Ollama)
```

---

<<<<<<< HEAD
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
=======
## 🔧 Development

### Local Development (without Docker)

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start Neo4j (Docker)
docker run -d \
  --name neo4j \
  -p 7474:7474 \
  -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/clawmind123 \
  neo4j:5.15.0-community

# Run the API
python start.py --reload
```

### Running Tests

```bash
cd backend
pytest tests/ -v
>>>>>>> af26c1c (Initial commit: ClawMind v2 Phase 2 progress - LLM entity extraction + semantic search with Ollama)
```

---

<<<<<<< HEAD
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
=======
## 📖 API Documentation

Once the server is running, visit:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI JSON**: http://localhost:8000/openapi.json

### Key Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v1/ingest` | POST | Ingest content into knowledge graph |
| `/v1/ingest/batch` | POST | Batch ingest multiple items |
| `/v1/query` | GET | Search knowledge graph |
| `/v1/query/semantic` | POST | Semantic vector search |
| `/health` | GET | Health check |

---

## 🔌 OpenClaw Integration

See [docs/openclaw-integration.md](docs/openclaw-integration.md) for detailed integration guide.

Quick example:

```python
# In your OpenClaw Skill
import httpx

async def on_chat_complete(session, message):
    # Push to ClawMind
    async with httpx.AsyncClient() as client:
        await client.post(
            "http://localhost:8000/v1/ingest",
            json={
                "content": message.text,
                "source": "openclaw",
                "user_id": session.user_id,
                "session_id": session.id
            }
        )
```
>>>>>>> af26c1c (Initial commit: ClawMind v2 Phase 2 progress - LLM entity extraction + semantic search with Ollama)

---

## 🗺️ Roadmap

<<<<<<< HEAD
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
=======
### v2.0 (Current - MVP)
- [x] Basic FastAPI + Neo4j setup
- [x] /ingest and /query endpoints
- [x] Simple entity extraction
- [x] Docker Compose deployment

### v2.1 (Next)
- [ ] LLM-based entity extraction (OpenAI)
- [ ] Vector similarity search
- [ ] Graph visualization API
- [ ] Redis caching layer

### v2.2
- [ ] Multi-tenant support
- [ ] Access control & permissions
- [ ] Audit logging
- [ ] Performance monitoring
>>>>>>> af26c1c (Initial commit: ClawMind v2 Phase 2 progress - LLM entity extraction + semantic search with Ollama)

---

## 🤝 Contributing

<<<<<<< HEAD
Issues and pull requests are welcome!
=======
Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.
>>>>>>> af26c1c (Initial commit: ClawMind v2 Phase 2 progress - LLM entity extraction + semantic search with Ollama)

---

## 📄 License

<<<<<<< HEAD
MIT License - see LICENSE file for details

---

**Built with ❤️ for the OpenClaw community**
=======
MIT License - see [LICENSE](LICENSE) file for details.

---

## 💬 Support

- 🐛 [Issue Tracker](https://github.com/yourusername/clawmind-v2/issues)
- 💡 [Discussions](https://github.com/yourusername/clawmind-v2/discussions)
- 📧 Email: carolchanv@gmail.com

---

Made with ❤️ for AI agents everywhere.
>>>>>>> af26c1c (Initial commit: ClawMind v2 Phase 2 progress - LLM entity extraction + semantic search with Ollama)
