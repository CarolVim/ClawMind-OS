# Query Routing - 查询路由设计文档

## 🎯 问题背景

之前的问题：
```
"最新 openclaw 更新" → LLM 在无约束下，直接从 ClawMind (memory) 召回结果
→ 把历史数据当最新数据，结果错误
```

**根因**: LLM 没有"数据源边界意识"

**解决方案**: 增加一层 **Query Routing (查询路由)**，在查询执行前强制分类，约束数据源使用。

## 🏗️ 架构设计

```
用户 Query
    ↓
[Query Router] ← 规则-based 快速分类
    ↓
┌───────────┴───────────┐
↓                       ↓
real_time 实时查询    historical 历史查询
  → ONLY search        → ONLY memory
  → ❌ 禁止memory       → ❌ 禁止search
```

## 🔍 分类规则

| 分类 | 说明 | 匹配关键词 | search | memory |
|------|------|-----------|--------|--------|
| **real_time** | 实时/最新信息 | `最新`, `今天`, `天气`, `新闻`, `更新`, `价格`... | ✅ 必须 | ❌ 禁止 |
| **historical** | 历史/记忆查询 | `之前`, `上次`, `历史`, `记录`, `我们聊过`... | ❌ 禁止 | ✅ 必须 |
| **factual** | 事实性问题 | `什么是`, `怎么`, `如何`, `为什么`... | ✅ 优先 | ✅ 允许 |
| **conceptual** | 概念/内部知识 | `我们的`, `我的项目`, `ClawMind`, `OpenClaw`, `架构`... | ❌ 禁止 | ✅ 优先 |
| **general** | 通用问题 | (无关键词匹配) | ✅ 允许 | ✅ 允许 |

## 🚀 API 使用方式

### 1. 路由查询

```http
POST /v1/route
Content-Type: application/json

{
  "query": "最新 OpenClaw 更新",
  "user_id": "optional_user_id"
}
```

**响应示例**:

```json
{
  "query": "最新 OpenClaw 更新",
  "classification": {
    "category": "real_time",
    "confidence": 1.0,
    "reasoning": "匹配关键词『最新、更新、OpenClaw』，分类为real_time",
    "keywords_matched": ["最新", "更新", "openclaw"],
    "should_use_search": true,
    "should_use_memory": false
  },
  "recommended_source": "search",
  "constraints": {
    "memory_forbidden": true,
    "search_forbidden": false
  }
}
```

### 2. 遵守约束！

在执行查询时，**必须遵守约束**:

- 如果 `constraints.memory_forbidden = true` → **禁止调用 ClawMind**
- 如果 `constraints.search_forbidden = true` → **禁止调用 web search**

### 3. 验证违规（可选）

如果你想做二次验证，可以用：

```python
from app.services.query_router import QueryRouter

router = QueryRouter()
is_violation, reason = router.check_violation(
    query="最新 OpenClaw 更新",
    used_memory=True,  # LLM 误用了memory
    used_search=False
)
# is_violation = True → 需要拦截
```

## 🔌 OpenClaw 集成指南

### Step 1: 在收到用户query后，先调用路由

```javascript
// Pseudocode
async function handleUserQuery(query) {
  // 1. 先调用路由服务分类
  const routeResp = await fetch('/v1/route', {
    method: 'POST',
    body: JSON.stringify({ query })
  });
  const route = await routeResp.json();
  
  // 2. 根据约束准备数据源
  const sources = [];
  if (route.classification.should_use_search) {
    sources.push('search');
  }
  if (route.classification.should_use_memory) {
    sources.push('memory');
  }
  
  // 3. 只允许从允许的数据源获取信息
  const results = await Promise.all(
    sources.map(src => src == 'search' ? webSearch(query) : clawmindQuery(query))
  );
  
  // 4. 整理结果给LLM作答
  return generateAnswer(query, results);
}
```

### Step 2: 在 Prompt 加上这句（补充措施）

```
memory 中的数据属于"历史知识"，不能用于回答"最新/实时"问题。如果你需要最新信息，必须使用搜索工具。
```

## 📊 数据模型升级

所有新存入 `Memory` 节点现在增加了字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `timestamp` | string (ISO) | 时间戳 |
| `source_type` | string | `internal` 固定 |
| `realtime` | boolean | `false` 固定 (internal 都不是实时数据) |

未来可以扩展支持：
- `source_type: "external"` 来自搜索的实时数据
- `realtime: true` 标记这是实时数据

## 📈 优先级实现建议

按你之前说的顺序来：

1. ✅ **Add Query Router** → 已经完成了！
2. ✅ **search 禁用 memory** → 由 routing 约束保证
3. ⏳ **Validator 拦截** → 已经提供了 `RoutingValidator`
4. ⏳ **Prompt 修正** → 需要在 OpenClaw 端加上那一句

## 🧪 测试结果

已通过单元测试，测试用例结果：

| Query | Classification | Constraint | Correct |
|-------|-----------------|------------|---------|
| `最新 openclaw 更新` | real_time | memory❌ | ✅ |
| `OpenClaw 最新新闻` | real_time | memory❌ | ✅ |
| `我之前说过那个项目` | conceptual | search❌ | ✅ |
| `今天上海天气` | real_time | memory❌ | ✅ |
| `ClawMind 是什么` | conceptual | search❌ | ✅ |
| `我们的项目进度` | conceptual | search❌ | ✅ |

完美命中！

## 🎯 效果预期

实现这个之后：
- 当用户问"最新更新" → 会强制走搜索 **不会误用 memory**
- 当用户问"我们之前聊过" → 会强制走 memory **不会浪费搜索配额**
- 从"LLM 随机决定" → 变成"规则强制约束"，从根源解决问题
