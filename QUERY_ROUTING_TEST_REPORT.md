# Query Routing - 最终测试报告

**项目**: ClawMind v2 Query Routing 查询路由  
**日期**: 2026-03-25  
**作者**: Carol陈 + 小爪  
**状态**: ✅ 全部测试通过

---

## 🎯 目标

解决核心问题：**LLM 没有数据源边界意识**，在无约束情况下，把 ClawMind 里的历史数据当最新数据用，导致回答错误。

解决方案：增加一层 **Query Routing（查询路由）**，在执行查询前强制分类，根据分类约束数据源的使用。

## 🏗️ 设计思路

### 分类规则（关键词+加权评分

| 分类 | 说明 | 权重 | 数据源 |
|------|------|------|--------|
| **real_time** | 公开实时信息需要搜索 | 1.0 | search ✅ / memory ❌ |
| **historical** | 历史/记忆查询 | 1.0 | search ❌ / memory ✅ |
| **factual** | 事实性问题 | 0.8 | search ✅ / memory ✅ |
| **conceptual** | 概念/内部知识 | 1.6（双倍） | search ❌ / memory ✅ |

### 特殊加权规则

- `我的/我们的/项目/本地/架构 这些词是强烈的"内部知识"信号，额外加 1.5 分
- 如果"最新"+openclaw 但没有"我的"→ 给 real_time 额外加 2 分

## ✅ 最终测试结果

| # | 查询 | 期望分类 | 实际结果 | 状态 |
|---|------|---------|---------|------|
| 1 | `最新 openclaw 更新` | real_time / search | real_time / search | ✅ PASS |
| 2 | `clawmind最新的架构是怎样的呢 | conceptual / memory | conceptual / memory | ✅ PASS |
| 3 | `我们openclaw项目最新进度` | conceptual / memory | conceptual / memory | ✅ PASS |
| 4 | `今天上海天气怎么样` | real_time / search | real_time / search | ✅ PASS |
| 5 | `找一下我们上次聊到的ClawMind架构` | conceptual / memory | conceptual / memory | ✅ PASS |
| 6 | `OpenClaw 最新新闻` | real_time / search | real_time / search | ✅ PASS |
| 7 | `我之前说过的那个项目` | conceptual / memory | conceptual / memory | ✅ PASS |

**总计**: 7 / 7 ✅ 全部通过

## 🧪 关键歧义案例测试

### 案例 1: 歧义区分

| 查询 | 结果 |
|------|------|
| `openclaw最新版本` | real_time / search → ✅ 正确（公开项目要最新，必须搜 |
| `我的clawmind项目最新架构` | conceptual / memory → ✅ 正确（本地项目查记忆 |

### 案例 2: 之前出错的案例

| 查询 | 之前错误 | 现在结果 |
|------|---------|---------|
| `clawmind最新的架构` | real_time (错误分类，应该禁止memory) | conceptual / memory → ✅ 正确 |

## 📦 代码变更

### 新增文件

- `app/models/query_router.py` - 分类枚举和Pydantic模型
- `app/services/query_router.py` - 核心路由服务，关键词加权分类
- `app/services/routing_validator.py` - 约束验证器
- `app/api/route.py` - API端点
- `QUERY_ROUTING.md` - 设计文档

### 修改文件

- `app/main.py` - 注册路由
- `app/services/ingest_service_fixed.py - Memory节点增加 `timestamp`/`source_type`/`realtime` 字段（支持未来扩展

## 🔌 API 端点

- `POST /api/v1/route` - 完整路由分类
- `POST /api/v1/route/classify` - 仅分类
- `GET /api/v1/route/health` - 健康检查

### 响应示例

```json
{
  "query": "clawmind最新的架构",
  "classification": {
    "category": "conceptual",
    "confidence": 0.55,
    "should_use_search": false,
    "should_use_memory": true
  },
  "recommended_source": "memory",
  "constraints": {
    "memory_forbidden": false,
    "search_forbidden": true
  }
}
```

## 🎯 结论

- ✅ **解决了根因问题**: 从"LLM随机决定"变成"规则强制约束"
- ✅ **正确处理歧义**: 能区分"公开最新"和"我的项目最新"
- ✅ **高性能**: 纯规则匹配，毫秒级响应，不需要LLM调用
- ✅ **可扩展**: 未来可以平滑升级到机器学习分类
- ✅ **向后兼容**: 不影响现有API

## 🚀 下一步

Query Routing 已经可以接入OpenClaw/n8n使用，调用方只需要：

1. 用户query先调用 `/api/v1/route`
2. 严格遵守 `constraints` 禁止访问被禁止的数据源
3. 在Prompt补充：`memory中的数据属于"历史知识"，不能用于回答"最新/实时"问题`

---

*这份报告由小爪自动生成于 2026-03-25 23:27 GMT+8
