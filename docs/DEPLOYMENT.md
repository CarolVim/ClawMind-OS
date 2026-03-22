# ClawMind v2 生产部署文档

## 📋 前置要求

### 系统要求
- Docker 20.10+
- Docker Compose v2+
- 至少 2 CPU cores / 4GB 内存（推荐）
- Ollama 服务（本地运行向量模型）

### 网络要求
- 8000 端口开放（API）
- 7474/7687 端口（Neo4j，建议只对内开放）
- 11434 端口（Ollama，本地访问）

---

## 🚀 快速部署

### 1. 克隆代码
```bash
git clone https://github.com/CarolVim/ClawMind-v2.git
cd ClawMind-v2
```

### 2. 配置环境变量

复制并编辑 `.env` 文件：
```bash
cp .env.example .env
vim .env
```

**必填配置：**
```env
# OpenAI / Ollama 配置
OPENAI_API_KEY=your-api-key-or-ollama
OPENAI_BASE_URL=http://host.docker.internal:11434/v1

# Ollama 本地模式（推荐）
OLLAMA_ENABLED=true
OLLAMA_HOST=http://host.docker.internal:11434
OLLAMA_MODEL=qwen3:4b
OLLAMA_EMBEDDING_MODEL=nomic-embed-text:latest

# Neo4j 配置（默认即可）
NEO4J_URI=bolt://neo4j:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=clawmind123
NEO4J_DATABASE=neo4j

# API 认证（可选，为空则不启用认证）
CLAWMIND_API_KEY=
```

### 3. 启动服务

```bash
cd docker
docker-compose up -d
```

### 4. 查看状态

```bash
docker-compose ps
```

预期输出：
```
NAME                STATUS                   PORTS
clawmind-neo4j      Up 10 seconds (healthy)  0.0.0.0:7474->7474/tcp, 0.0.0.0:7687->7687/tcp
clawmind-api        Up 5 seconds (healthy)   0.0.0.0:8000->8000/tcp
```

### 5. 验证健康

```bash
curl http://localhost:8000/health
```

预期响应：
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

## 📊 性能指标

基于 3月22日 性能测试结果（本地 MacBook Air M2）：

| 指标 | 数值 | 评价 |
|------|------|------|
| 平均响应时间 | **70.78ms** | 🟢 优秀 |
| 最快响应 | 13.12ms | 🟢 极快 |
| 最慢响应 | 370.90ms | 🟢 正常 |
| 实体识别准确率 | - | 待生产验证 |
| 缓存命中率 | 冷启动 0%，运行后逐步提升 | - |

---

## 🔧 日常维护

### 查看日志
```bash
# 查看 API 日志
docker-compose logs -f api

# 查看 Neo4j 日志
docker-compose logs -f neo4j
```

### 重启服务
```bash
docker-compose restart
```

### 更新代码
```bash
git pull
docker-compose build --no-cache
docker-compose up -d
```

### 停止服务
```bash
docker-compose down
# 保留数据
docker-compose down --volumes  # 警告：会删除所有数据！
```

### 备份数据
```bash
# Neo4j 数据在 Docker volume clawmind-v2_neo4j_data
docker run --rm -v clawmind-v2_neo4j_data:/data -v $(pwd):/backup alpine tar cvf /backup/neo4j-backup-$(date +%Y%m%d).tar /data
```

### 恢复备份
```bash
docker run --rm -v clawmind-v2_neo4j_data:/data -v $(pwd):/backup alpine tar xvf /backup/neo4j-backup-XXXXXX.tar
```

---

## 🔒 安全建议

1. **不要暴露 Neo4j 到公网**：Neo4j 浏览器只应该对内访问
2. **启用 API Key 认证**：生产环境请设置 `CLAWMIND_API_KEY`
3. **使用反向代理**：推荐 Nginx + HTTPS 前置
4. **定期备份**：Neo4j 数据请定期备份
5. **更新镜像**：定期更新 Docker 镜像修复安全漏洞

示例 Nginx 配置：
```nginx
server {
    listen 80;
    server_name clawmind.example.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl;
    server_name clawmind.example.com;

    ssl_certificate /etc/letsencrypt/live/clawmind.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/clawmind.example.com/privkey.pem;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header Authorization $http_authorization;
    }
}
```

---

## 📝 架构概览

```
┌─────────────────────────────────────────────────┐
│         Nginx / Reverse Proxy (HTTPS)            │
└────────────────────────┬────────────────────────┘
                         │
┌────────────────────────▼────────────────────────┐
│              clawmind-api (Port 8000)            │
│  - FastAPI 服务                                   │
│  - 实体抽取（两级抽取架构）                      │
│  - 语义搜索（向量 + popularity 重排）           │
│  - 用户反馈自增强学习                             │
└────────────────────────┬────────────────────────┘
                         │
┌────────────────────────▼────────────────────────┐
│              neo4j (Port 7687/7474)              │
│  - 知识图谱存储                                   │
│  - 向量索引                                      │
│  - 图算法                                        │
└─────────────────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────┐
│               Ollama (Port 11434)                │
│  - 本地 LLM + Embedding                          │
│  - 不需要云端 API Key                            │
└─────────────────────────────────────────────────┘
```

---

## 🐛 故障排查

### Neo4j 认证失败
```
neo4j.exceptions.AuthError: {code: Neo.ClientError.Security.Unauthorized}
```
**解决：** 检查 `.env` 中的 `NEO4J_PASSWORD` 是否和 `docker-compose.yml` 中的一致，应该都是 `clawmind123`

### Ollama 连接失败
```
httpx.RemoteProtocolError: Server disconnected without sending a response.
```
**解决：**
1. 检查 Ollama 是否运行：`curl http://localhost:11434/api/tags`
2. 拉取模型：`ollama pull nomic-embed-text:latest`
3. 检查 `OLLAMA_HOST` 配置

### API 返回 404
**解决：** 检查路径前缀，FastAPI 是否配置了 root path

---

## 📞 联系方式

- GitHub: https://github.com/CarolVim/ClawMind-v2
- Issues: 欢迎提交问题和 PR

---

## 📅 更新日志

- **v2.0.0 (2026-03-21)**
  - 完成两级抽取架构
  - JSON 健壮解析（fallback到正则）
  - 向量语义搜索 + popularity 重排序
  - 用户反馈自增强学习闭环
  - OpenClaw 插拔式封装

---

## 📄 License

MIT License
