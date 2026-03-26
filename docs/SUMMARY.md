# 📚 ClawMind 文档汇总

**项目名称：** ClawMind - 个人 AI 认知操作系统  
**版本：** v2.0  
**最后更新：** 2026-03-26  
**状态：** 核心架构完成，全部测试通过

---

## 📁 文档清单

| 文档 | 位置 | 说明 |
|------|------|------|
| 完整架构需求规格说明书 | `architecture-requirements.md` | 完整系统架构，所有模块详细设计、接口定义、配置、流程图 |
| 本文档 | `SUMMARY.md` | 完整文档汇总，包含所有历史开发记录 |

---

## 🧠 核心代码模块

| 模块 | 文件 | 功能 | 测试数 | 状态 |
|------|------|------|--------|------|
| 🔋 **Energy Model 能量模型** | `backend/app/services/energy_model.py` | AI OS 核心调度，决定什么时候该思考什么时候该沉默 | 18 | ✅ 通过 |
| 🛡️ **Cognitive Immune System 认知免疫系统** | `backend/app/services/cognitive_guard.py` | 三道防线防偏见防认知锁死 | 16 | ✅ 通过 |
| 🧠 **Developmental Memory 成长性记忆** | `backend/app/services/developmental_memory.py` | 三类记忆真学习用户，改变未来思考方式 | 9 | ✅ 通过 |
| 👤 **Persona Stability 人格稳定性** | `backend/app/services/persona.py` | 三层锁定防止人格漂移 | 6 | ✅ 通过 |
| 🔄 **Agent Lifecycle 生命周期管理** | `backend/app/services/lifecycle.py` | 六阶段状态机，解决状态循环 | 13 | ✅ 通过 |
| 🛡️ **Execution Guard 执行防护** | `backend/app/services/execution_guard.py` | 伪执行检测，只认证据不认嘴 | 6 | ✅ 通过 |
| **总计** | | | **62** | ✅ **全部通过** |

### 测试文件

| 文件 | 测试数 |
|------|--------|
| `backend/tests/test_energy_model.py` | 18 |
| `backend/tests/test_cognitive_guard.py` | 16 |
| `backend/tests/test_persona_developmental.py` | 15 |
| `backend/tests/test_lifecycle.py` | 13 |
| `backend/tests/test_execution_guard.py` | 6 |

---

## 🏛️ 完整六层架构

```
┌─────────────────────────────────────────────────────────────────────┐
│ 🔋  Energy Model          能量模型调度          ←  AI OS 核心调度器    │
├─────────────────────────────────────────────────────────────────────┤
│ 🛡️  Cognitive Immune System   认知免疫系统      ←  防偏见防认知锁死    │
├─────────────────────────────────────────────────────────────────────┤
│ 🧠  Developmental Memory    成长性记忆          ←  真·学习用户          │
├─────────────────────────────────────────────────────────────────────┤
│ 👤  Persona Stability      人格稳定性          ←  防止人格漂移          │
├─────────────────────────────────────────────────────────────────────┤
│ 🔄  Agent Lifecycle         生命周期管理        ←  状态流程控制          │
├─────────────────────────────────────────────────────────────────────┤
│ 🛡️  Execution Guard         执行防护            ←  防伪执行防幻觉        │
├─────────────────────────────────────────────────────────────────────┤
│ 📊  Knowledge Graph         知识图谱            ←  存储认知图            │
├─────────────────────────────────────────────────────────────────────┤
│ 📦  Persistence Layer       持久化层            ←  存储数据              │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🔑 核心设计原则演进

| 阶段 | 问题 | 解决方案 | 设计原则 |
|------|------|----------|----------|
| 1 | 伪执行幻觉 | Execution Guard | **没有证据就是没执行** |
| 2 | 重复汇报环 | 六阶段生命周期 | **状态可以持续，但行为必须一次性** |
| 3 | 稳定 vs 聪明悖论 | 三层自主权金字塔 | **选择性放权，分级自主权** |
| 4 | 人格漂移 | 三层锁定 | **人格锁死在系统层** |
| 5 | 不会成长 | 成长性记忆 | **记忆不是存储事实，而是改变未来思考方式** |
| 6 | 成长→认知僵化 | 认知免疫系统 | **不要阻止偏见，要检测+校正偏见** |
| 7 | 无限消耗→token爆炸 | 能量模型 | **真正的智能不是会思考，而是知道什么时候不思考** |

---

## 🗺️ 完整请求处理流程

```
用户输入 (user_id, question, importance_score)
    ↓
【能量模型】检查重要性
    ↓ 重要性 < 激活阈值 → ✖️ 保持沉默，不处理
    ↓ 重要性 ≥ 激活阈值 → ✅ 激活，恢复能量
    ↓
【知识图谱】查询相似问题 → 得到相似度列表
    ↓
【成长性记忆】加载用户经验 → 构建用户画像 → 生成推理调整提示
    ↓
【认知免疫系统】三道防线检查
    - 新颖性检测：相似度 > 0.8 → 强制重新分析
    - 策略多样性：连续重复 → 强制生成替代方案+反向方案
    - 怀疑注入：周期性 → 自问"我可能错在哪里"
    ↓
【人格稳定性】拼入人格一致性提示
    ↓
【生命周期管理器】六阶段推进
    INIT → PLAN → EXECUTE → VERIFY → REPORT → IDLE
    规则：无计划不执行，无验证不汇报，完成即IDLE
    ↓
【执行过程】每个工具调用
    - 生命周期检查（阶段正确？有计划？）
    - 自主权检查（等级足够？）
    - 能量检查（剩余足够？）
    - 执行后记录证据 → 扣除能量
    ↓
【验证阶段】Execution Guard 检查证据
    通过 → 允许汇报 / 不通过 → 返回 EXECUTE 重试
    ↓
【输出】拼接所有提示 → LLM 生成
    ↓
【后处理】
    - PersonaValidator 检查一致性
    - 记录结果到成长性记忆 → KG 持久化
    - 记录策略使用到认知免疫系统
    - 扣除能量
    - 生命周期 → IDLE
    ↓
【结束】等待下一次触发
```

---

## 📊 知识图谱设计

### 节点类型

| 节点类型 | 说明 |
|----------|------|
| `ExperienceNode` ⭐ | 经验节点，存储 `User ↔ Decision Pattern ↔ Outcome` |
| `Document` | 用户文档/笔记 |
| `Entity` | 实体（概念、人物、项目、技术）|
| `Concept` | 抽象概念 |
| `Task` | 任务 |
| `User` | 用户 |

### 关系类型

| 关系 | 说明 |
|------|------|
| `HAS_EXPERIENCE` | 用户 → 经验节点 |
| `SUCCESSFUL_STRATEGY` | 用户 → 成功策略 |
| `SIMILAR_TO` | 问题 → 相似问题 |
| `CONTAINS_ENTITY` | 文档 → 实体 |
| `RELATED_TO` | 实体 → 相关实体 |

---

## ⚙️ 配置参数总览

```yaml
# Energy Model
energy:
  initial_energy: 100          # 会话初始总能量
  low_energy_threshold: 30     # 低于此进入低能量简化模式
  activation_threshold: 0.3    # 重要性低于此不激活
  energy_recovery_on_new_session: 100  # 新会话恢复能量

# Cognitive Immune System
immune:
  similarity_threshold: 0.8    # 相似度高于此强制重新分析
  max_repeated_strategy: 3     # 连续重复多少次触发多样性检查
  strategy_history_size: 10    # 策略历史长度
  doubt_injection_interval: 5  # 每多少次决策注入一次怀疑

# Lifecycle
lifecycle:
  default_autonomy_level: L1_EXECUTION

# Knowledge Graph
kg:
  similarity_search_top_k: 5
  similarity_threshold: 0.5
```

### 能量消耗表

| 行为类型 | 消耗能量 |
|----------|---------|
| SIMPLE_ANSWER（简单回答） | 5 |
| REPORTING（汇报） | 8 |
| PLANNING（规划） | 15 |
| DEEP_REASONING（深度推理） | 15 |
| TOOL_CALL（调用工具） | 20 |
| REFLECTION（反思） | 25 |
| MULTI_AGENT_CALL（多Agent协作） | 30 |

---

## 🎯 自主权层级

| 层级 | 名称 | 自主权 | 适用场景 |
|------|------|--------|----------|
| L1 | 执行控制 | 零自主，只执行明确任务 | 代码执行、系统修改 |
| L2 | 策略自主 | 有限自主，提方案需要确认 | 项目规划、问题排查 |
| L3 | 战略自主 | 开放自主，提建议需要确认 | 目标调整、长期规划 |

---

## 🔒 人格三层锁定

| 锁定 | 说明 |
|------|------|
| **Role Lock 角色锁** | 系统层固定身份，永远知道「我是谁」 |
| **Decision Style Lock 决策风格锁** ⭐ | 思考方式始终一致，用户形成认知习惯 |
| **Boundary Lock 边界锁** | 明确允许/禁止行为，输出前检查 |

默认禁止行为：
- 情绪讨好
- 随意认同错误观点
- 过度鼓励
- 自我表演
- 偏离角色
- 重复汇报同一内容

---

## 📝 开发日志（按时间倒序）

### 2026-03-26

- ✅ 完成 **Execution Guard** 伪执行检测模块
- ✅ 完成 **Agent Lifecycle** 六阶段生命周期管理 + 三层自主权
- ✅ 完成 **Persona Stability** 人格稳定性三层锁定
- ✅ 完成 **Developmental Memory** 成长性记忆
- ✅ 完成 **Cognitive Immune System** 认知免疫系统三道防线
- ✅ 完成 **Energy Model** 能量模型调度
- ✅ 所有 62 个测试全部通过
- ✅ 完整架构需求文档完成

---

## ✅ 当前项目状态

- ✅ 所有核心六层架构编码完成
- ✅ 所有 62 个单元测试全部通过
- ✅ 完整架构需求文档完成
- ✅ 知识图谱结构设计完成
- ✅ 所有核心接口定义完成
- 📍 当前阶段：核心架构完成，准备集成测试

---

## 📍 项目演进路径

| 阶段 | 状态 |
|------|------|
| Execution Guard 伪执行检测 | ✅ 完成 |
| 六阶段生命周期 + 三层自主权 | ✅ 完成 |
| 人格稳定性三层锁定 | ✅ 完成 |
| 成长性记忆 | ✅ 完成 |
| 认知免疫系统 | ✅ 完成 |
| 能量模型 | ✅ 完成 |
| 集成测试 | 🔄 下一步 |
| UI 整合 | 🔜 下一步 |

---

**文档结束** 🎯

ClawMind - 个人 AI 认知操作系统  
https://github.com/[your-org]/clawmind
