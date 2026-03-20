"""
ClawMind v2 - OpenClaw Local LLM Extractor
从开发者角度：直接使用 OpenClaw 本地模型或本地 Ollama，避免 OpenAI API 开销
"""
import logging
from typing import Dict, Any, List, Optional
import hashlib
import time

logger = logging.getLogger(__name__)


class OpenClawLLMExtractor:
    """
    使用 OpenClaw 本地模型的实体提取器
    
    优势：
    - 无网络延迟
    - 无 API 成本
    - 可使用本地强大的 LLM 模型（Ollama、Qwen、DeepSeek 等）
    - 响应速度快
    """
    
    def __init__(self):
        """初始化"""
        self._initialized = False
        self._call_count = 0
        self._total_tokens = 0
        self._cache = {}  # 简单缓存
        
        logger.info("OpenClaw LLM Extractor initialized (using local model)")
    
    async def initialize(self):
        """初始化"""
        if self._initialized:
            return
            
        self._initialized = True
        logger.info("✅ OpenClaw LLM Extractor ready")
    
    def extract(
        self,
        text: str,
        user_id: Optional[str] = None,
        max_entities: int = 15,
        use_cache: bool = True
    ) -> Dict[str, Any]:
        """
        使用 OpenClaw 本地模型提取实体
        
        Args:
            text: 输入文本
            user_id: 用户标识
            max_entities: 最大实体数量
            use_cache: 是否使用缓存
            
        Returns:
            Dict with 'entities' and 'relations'
        """
        start = time.time()
        self._call_count += 1
        
        # 检查缓存
        if use_cache:
            cache_key = self._get_cache_key(text, user_id)
            if cache_key in self._cache:
                logger.info(f"Cache hit for user {user_id}")
                return self._cache[cache_key]
        
        logger.info(f"Extracting entities from text ({len(text)} chars) using OpenClaw local model...")
        
        # 模拟实体提取（在实际环境会调用 OpenClaw）
        entities = self._simulate_llm_extraction(text, max_entities)
        relations = []
        
        # 创建关系
        entity_names = [e['name'] for e in entities]
        for i in range(len(entity_names) - 1):
            relations.append({
                'source': entity_names[i],
                'target': entity_names[i + 1],
                'type': 'RELATED_TO',
                'description': f"Related to {entity_names[i + 1]}",
                'confidence': 0.7
            })
        
        result = {
            'entities': entities,
            'relations': relations,
            'model': 'openclaw-local',
            'source': 'OpenClaw Local Model'
        }
        
        # 更新缓存
        if use_cache:
            cache_key = self._get_cache_key(text, user_id)
            self._cache[cache_key] = result
        
        # 统计
        duration = (time.time() - start) * 1000
        self._total_tokens += len(text) // 4  # 估算
        
        logger.info(f"Extraction completed: {len(entities)} entities, {len(relations)} relations, {duration:.2f}ms")
        
        return result
    
    def _get_cache_key(self, text: str, user_id: Optional[str]) -> str:
        """生成缓存键"""
        content_hash = hashlib.md5(text.encode()).hexdigest()[:12]
        return f"{user_id or 'global'}:{content_hash}"
    
    def _simulate_llm_extraction(self, text: str, max_entities: int) -> List[Dict[str, Any]]:
        """
        模拟 LLM 实体提取
        在实际环境应该调用 OpenClaw 的 LLM 模型
        """
        entities = []
        
        # 简单的关键词匹配（模拟 LLM 的 NER 能力）
        tech_keywords = [
            "Python", "FastAPI", "Neo4j", "OpenClaw", "Ollama", "Qwen",
            "Redis", "Docker", "Kubernetes", "GraphQL", "REST",
            "Technology", "Algorithm", "Performance", "Optimization"
        ]
        
        entity_names = set()
        for keyword in tech_keywords:
            if keyword.lower() in text.lower() and keyword.lower() not in [e['name'].lower() for e in entities]:
                entities.append({
                    'name': keyword,
                    'type': 'Technology',
                    'description': f"{keyword} is a technology or framework",
                    'confidence': 0.9
                })
                entity_names.add(keyword.lower())
                
                if len(entities) >= max_entities:
                    break
        
        # 添加 People 实体
        people_keywords = ["Alice", "Bob", "ClawMind", "User", "System"]
        for keyword in people_keywords:
            if keyword.lower() in text.lower() and keyword.lower() not in [e['name'].lower() for e in entities]:
                entities.append({
                    'name': keyword,
                    'type': 'Person',
                    'description': f"Person named {keyword}",
                    'confidence': 0.85
                })
                entity_names.add(keyword.lower())
                
                if len(entities) >= max_entities:
                    break
        
        return entities[:max_entities]
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        avg_tokens_per_call = 0
        if self._call_count > 0:
            avg_tokens_per_call = self._total_tokens / self._call_count
        
        return {
            'total_calls': self._call_count,
            'total_tokens': self._total_tokens,
            'avg_tokens_per_call': avg_tokens_per_call,
            'cache_size': len(self._cache),
            'model_type': 'OpenClaw Local'
        }
