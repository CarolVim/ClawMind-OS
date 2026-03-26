#!/usr/bin/env python3
"""
Initialize ClawMind architecture knowledge graph in Neo4j
Create all node types and relationships based on the architecture design

Author: ClawMind Team
Date: 2026-03-26
"""

from neo4j import GraphDatabase
import os
from typing import List, Dict
from dataclasses import asdict

# 配置 - Arua Neo4j
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://arc1.aruarank.com:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "clawmind")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "clawmindclawmind")


# 架构模块定义
ARCHITECTURE_MODULES = [
    {
        "name": "EnergyModel",
        "description": "能量模型调度 - AI OS 核心调度器，决定什么时候该思考什么时候该沉默",
        "type": "CORE",
        "depends_on": [],
        "test_count": 18,
        "status": "COMPLETED",
    },
    {
        "name": "CognitiveImmuneSystem",
        "description": "认知免疫系统 - 三道防线防偏见防认知锁死",
        "type": "CORE",
        "depends_on": ["EnergyModel"],
        "test_count": 16,
        "status": "COMPLETED",
    },
    {
        "name": "DevelopmentalMemory",
        "description": "成长性记忆 - 三类记忆真学习用户，改变未来思考方式",
        "type": "CORE",
        "depends_on": ["KnowledgeGraph"],
        "test_count": 9,
        "status": "COMPLETED",
    },
    {
        "name": "PersonaStability",
        "description": "人格稳定性 - 三层锁定防止人格漂移",
        "type": "CORE",
        "depends_on": [],
        "test_count": 6,
        "status": "COMPLETED",
    },
    {
        "name": "AgentLifecycle",
        "description": "生命周期管理 - 六阶段状态机，解决状态循环",
        "type": "CORE",
        "depends_on": ["EnergyModel"],
        "test_count": 13,
        "status": "COMPLETED",
    },
    {
        "name": "ExecutionGuard",
        "description": "执行防护 - 伪执行检测，只认证据不认嘴",
        "type": "CORE",
        "depends_on": ["AgentLifecycle", "KnowledgeGraph"],
        "test_count": 6,
        "status": "COMPLETED",
    },
    {
        "name": "KnowledgeGraph",
        "description": "知识图谱 - 存储认知图",
        "type": "STORAGE",
        "depends_on": ["Persistence"],
        "test_count": 0,
        "status": "DESIGNED",
    },
    {
        "name": "Persistence",
        "description": "持久化层 - Neo4j + PostgreSQL + 向量存储",
        "type": "STORAGE",
        "depends_on": [],
        "test_count": 0,
        "status": "DESIGNED",
    },
]

# 节点类型定义
NODE_TYPES = [
    {
        "label": "ExperienceNode",
        "description": "经验节点，存储 User ↔ Decision Pattern ↔ Outcome",
        "properties": [
            "id: string",
            "experience_type: enum(identity/interaction/strategy)",
            "context: string",
            "user_pattern: string",
            "strategy_used: string",
            "outcome: enum(positive/neutral/negative)",
            "confidence: float",
            "occurrence_count: int",
            "positive_count: int",
            "negative_count: int",
            "created_at: datetime",
            "updated_at: datetime",
        ],
    },
    {
        "label": "Document",
        "description": "用户文档/笔记",
        "properties": ["id: string", "title: string", "content: string", "created_at: datetime"],
    },
    {
        "label": "Entity",
        "description": "实体（概念、人物、项目、技术）",
        "properties": ["id: string", "name: string", "description: string"],
    },
    {
        "label": "Concept",
        "description": "抽象概念",
        "properties": ["id: string", "name: string", "definition: string"],
    },
    {
        "label": "Task",
        "description": "任务",
        "properties": ["id: string", "name: string", "status: string", "created_at: datetime"],
    },
    {
        "label": "User",
        "description": "用户",
        "properties": ["id: string", "name: string", "cognitive_style: string"],
    },
    {
        "label": "Module",
        "description": "ClawMind 架构模块",
        "properties": [
            "name: string",
            "description: string",
            "type: string",
            "test_count: int",
            "status: string",
        ],
    },
]

# 关系类型定义
RELATION_TYPES = [
    {
        "type": "DEPENDS_ON",
        "description": "模块依赖关系",
    },
    {
        "type": "HAS_EXPERIENCE",
        "description": "用户 → 经验节点",
    },
    {
        "type": "SUCCESSFUL_STRATEGY",
        "description": "用户 → 成功过的策略",
    },
    {
        "type": "SIMILAR_TO",
        "description": "问题 → 相似问题",
    },
    {
        "type": "CONTAINS_ENTITY",
        "description": "文档 → 实体",
    },
    {
        "type": "RELATED_TO",
        "description": "实体 → 相关实体",
    },
]


def init_kg():
    """Initialize knowledge graph with ClawMind architecture"""
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

    with driver.session() as session:
        # 创建约束
        print("Creating constraints...")
        session.run("CREATE CONSTRAINT module_name_unique IF NOT EXISTS FOR (m:Module) REQUIRE m.name IS UNIQUE")

        # 创建模块节点
        print("Creating module nodes...")
        for module in ARCHITECTURE_MODULES:
            depends_on = module.pop("depends_on")
            session.run(
                """
                MERGE (m:Module {name: $name})
                SET m.description = $description
                SET m.type = $type
                SET m.test_count = $test_count
                SET m.status = $status
                """,
                module,
            )

            # 创建依赖关系
            for dep_name in depends_on:
                session.run(
                    """
                    MATCH (m:Module {name: $name})
                    MATCH (d:Module {name: $dep_name})
                    MERGE (m)-[:DEPENDS_ON]->(d)
                    """,
                    {"name": module["name"], "dep_name": dep_name},
                )

        # 创建节点类型定义
        print("Creating node type definitions...")
        for node_type in NODE_TYPES:
            # 我们用元数据节点存储类型定义
            session.run(
                """
                MERGE (nt:NodeType {label: $label})
                SET nt.description = $description
                SET nt.properties = $properties
                """,
                {
                    "label": node_type["label"],
                    "description": node_type["description"],
                    "properties": node_type["properties"],
                },
            )

        # 创建关系类型定义
        print("Creating relationship type definitions...")
        for rel_type in RELATION_TYPES:
            session.run(
                """
                MERGE (rt:RelationType {type: $type})
                SET rt.description = $description
                """,
                rel_type,
            )

    print("\n✅ Done! ClawMind architecture initialized in Neo4j:")
    print(f"   - {len(ARCHITECTURE_MODULES)} modules")
    print(f"   - {len(NODE_TYPES)} node types")
    print(f"   - {len(RELATION_TYPES)} relation types")

    driver.close()


if __name__ == "__main__":
    init_kg()
