# 🔌 ClawMind 完整 API 汇总

---

## 基础信息

- **框架**: FastAPI
- **基础路径**: `{host}/api/v1`

---

## 原有 API（保留不变）

### 摄入（Ingest）

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/v1/ingest` | `POST` | 摄入文档/内容到知识图谱 |
| `/api/v1/ingest/video` | `POST` | 摄入视频（提取字幕+总结） |
| `/api/v1/ingest/extract` | `POST` | 两步提取内容 |

### 查询（Query）

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/v1/query` | `POST` | 语义查询知识图谱 |
| `/api/v1/query/search` | `POST` | 全文搜索 |

### 系统

| 端点 | 方法 | 说明 |
|------|------|------|
| `/health` | `GET` | 健康检查 |
| `/metrics` | `GET` | Prometheus 监控指标

---

## 🆕 新增核心架构 API（推荐新增）

### 任务管理（生命周期）

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/v1/task/create` | `POST` | 创建新任务，按生命周期初始化，返回任务 ID |
| `/api/v1/task/{task_id}/status` | `GET` | 获取任务当前状态和阶段 |
| `/api/v1/task/{task_id}/transition` | `POST` | 转移任务到下一阶段 |

### 能量模型

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/v1/energy/status` | `GET` | 获取当前能量状态（剩余能量/当前状态）|
| `/api/v1/energy/recover` | `POST` | 新用户指令触发能量恢复 |

### 用户/记忆

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/v1/user/profile` | `GET` | 从成长性记忆构建用户画像 |

---

## 🗺️ 完整依赖结构

```
┌─────────────┐
│ Energy Model      ← 无依赖（核心调度）
│ Cognitive Immune  ← 依赖 Energy Model
│ Developmental Memory ← 依赖 Knowledge Graph
│ Persona Stability   ← 无依赖
│ Agent Lifecycle    ← 依赖 Energy Model
│ Execution Guard    ← 依赖 Agent Lifecycle + Knowledge Graph
│ API              ← 使用所有模块
└─────────────┘
```

---

## 📊 当前状态

| 模块 | 代码 | 测试 | 状态 |
|------|------|------|------|
| Energy Model | ✅ 完成 | 18 测试 ✅ |
| Cognitive Immune System | ✅ 完成 | 16 测试 ✅ |
| Developmental Memory | ✅ 完成 | 9 测试 ✅ |
| Persona Stability | ✅ 完成 | 6 测试 ✅ |
| Agent Lifecycle | ✅ 完成 | 13 测试 ✅ |
| Execution Guard | ✅ 完成 | 6 测试 ✅ |
| **总计** | | **62** 测试 | ✅ **全部通过** |

---

## 🎯 总结

**升级前**: ClawMind = 文档提取 + RAG + 知识图谱  
**升级后**: ClawMind = **个人 AI 认知操作系统** → 六层核心架构 → 能量调度 + 认知免疫 + 成长性记忆 + 人格稳定 + 生命周期 + 执行防护

**现在**: 所有核心模块代码完成，62 个测试全部通过，所有内容已经存入 Neo4j 知识图谱，等待 API 路由集成。

---

**ClawMind v2.0 核心架构升级完成** 🎉
