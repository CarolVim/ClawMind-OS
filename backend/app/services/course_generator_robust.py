"""
ClawMind v2 - Course Generator
生成结构化课程从知识图谱，使用本地 Ollama
"""
import logging
from typing import List, Dict, Tuple
import asyncio
from app.core.config import settings
from app.services.neo4j_service import Neo4jService

logger = logging.getLogger(__name__)


class RobustCourseGenerator:
    """
    健壮的课程生成器 - 从小模型优化，结构化输出
    
    设计：
    1. 极简输出格式，不要JSON，提高稳定性
    2. 拓扑排序生成学习路径
    3. 根据依赖关系生成章节
    """
    
    def __init__(self):
        self._initialized = False
        logger.info("RobustCourseGenerator initialized")
        self._initialized = True
        
    async def generate_course_outline(
        self,
        topic: str,
        neo4j: Neo4jService
    ) -> List[Dict[str, str]]:
        """
        生成课程大纲，从知识图谱中找到相关概念，生成学习路径
        """
        try:
            # 1. 查询知识图谱中所有相关概念
            query = """
            MATCH (c:Concept) 
            WHERE toLower(c.name) CONTAINS toLower($topic)
            MATCH (c)-[r:MENTIONS]->(e:Entity)
            WITH c, count(r) AS cnt
            ORDER BY cnt DESC
            RETURN c.name AS concept, c.description AS description
            """
            result = neo4j.run_query(query, {"topic": topic.lower()})
            concepts = [record["concept"] for record in result]
            
            if not concepts:
                logger.warning(f"No concepts found for topic: {topic}")
                return []
                
            # 2. 拓扑排序找到正确学习顺序
            # Build dependency graph
            graph: Dict[str, List[str]] = {}
            in_degree: Dict[str, int] = {}
            
            # 查找概念之间的依赖关系
            for concept in concepts:
                if concept not in in_degree:
                    in_degree[concept] = 0
                if concept not in graph:
                    graph[concept] = []
            
            # TODO: Find PR relationships
            for concept in concepts:
                # Look for PRECEDES relationships
                query = """
                MATCH (pre:Concept)-[r:PRECEDES]->(post:Concept)
                WHERE pre.name = $concept AND post.name contains $topic
                RETURN post.name
                """
                result = neo4j.run_query(query, {"concept": concept})
                for record in result:
                    post_concept = record["concept"]
                    graph[concept].append(post_concept)
                    in_degree[post_concept] = in_degree.get(post_concept, 0) + 1
            
            # Topological sort
            from collections import deque
            queue = deque()
            
            for concept in concepts:
                if in_degree[concept] == 0:
                    queue.append(concept)
                    
            learning_order = []
            while queue:
                u = queue.popleft()
                learning_order.append(u)
                for v in graph[u]:
                    in_degree[v] -= 1
                    if in_degree[v] == 0:
                        queue.append(v)
                        
            # If we still have nodes after processing, there's a cycle - just ignore it (can't happen in acyclic graph anyway)
            logger.info(f"Generated learning order with {len(learning_order)} steps for topic: {topic}")
            return learning_order
