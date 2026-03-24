"""
ClawMind v2 - Two-Stage Entity-Relation Extraction Pipeline
- Small model (local qwen3:4b) fast extraction first
- Big model (OpenAI GPT-4o-mini) fallback if small fails
- Robust JSON parsing with regex fallback
- Entity deduplication + Neo4j persistence
"""
import logging
import json
import re
from typing import List, Tuple, Dict, Optional
from openai import OpenAI
from app.core.config import settings

logger = logging.getLogger(__name__)


# ===============================
# 1️⃣ 配置 - 小模型（快速抽取）
# ===============================
SMALL_MODEL_CONFIG = {
    "model": settings.OLLAMA_MODEL if settings.OLLAMA_ENABLED else "qwen3:4b",
    "temperature": 0.2,
    "max_tokens": 150,
}

SMALL_MODEL_PROMPT = """你是一个结构化实体抽取工具。
任务：从文本中提取实体和关系。

实体类型：人名、组织、技术、产品、概念、位置、文档
关系类型：USES, CREATED_BY, PART_OF, RELATED_TO, MENTIONS, LOCATED_IN

要求：
1. 输出 JSON 格式结果，不允许额外文字。
2. JSON 格式：
{
  "entities": [
    {
      "name": "ClawMind",
      "type": "project"
    },
    {
      "name": "Neo4j",
      "type": "technology"
    }
  ],
  "relations": [
    "ClawMind USES Neo4j",
    "ClawMind USES FastAPI"
  ]
}
3. 如果无法提取实体，请返回：
{
  "entities": [],
  "relations": []
}
4. 避免多余换行或符号，保证 JSON 可解析。
5. entity 必须包含 name 和 type 两个字段。

# 🛑 强制终止规则（必须严格遵守）

任务完成后：
- 禁止输出任何总结文本
- 必须立即调用 `finish_task` 工具，参数 `result` 填写你的 JSON 结果
- 调用工具后立即停止，禁止继续生成
- 禁止自我对话，禁止重复输出"完成"

文本：
{text}
"""

# ===============================
# 2️⃣ 配置 - 大模型（兜底抽取）
# ===============================
BIG_MODEL_CONFIG = {
    "model": settings.OPENAI_MODEL if not settings.OLLAMA_ENABLED else settings.OLLAMA_MODEL,
    "temperature": 0.7,
    "max_tokens": 400,
}

BIG_MODEL_PROMPT = """请分析以下文本，提取关键实体和关系。

实体要求：
- 每个实体包含 name（名称）和 type（类型：person/org/technology/concept/location/document/project）
- 不要重复实体

关系要求：
- 关系格式: "Source TARGET_TYPE Target"，例如 "ClawMind USES Neo4j"
- 关系类型：USES, CREATED_BY, PART_OF, RELATED_TO, MENTIONS, LOCATED_IN

输出 JSON 格式：
{
  "entities": [
    {"name": "...", "type": "..."},
    ...
  ],
  "relations": [
    "Source TYPE Target",
    ...
  ]
}

# 🛑 强制终止规则（必须严格遵守）

任务完成后：
- 禁止输出任何总结文本
- 必须立即调用 `finish_task` 工具，参数 `result` 填写你的 JSON 结果
- 调用工具后立即停止，禁止继续生成
- 禁止自我对话，禁止重复输出"完成"

文本：
{text}
"""


class TwoStageEntityExtractor:
    """
    Two-Stage Entity-Relation Extraction Pipeline
    
    Architecture:
    1. Small local model tries fast extraction first (low cost, fast)
    2. If small fails, fallback to big model (OpenAI or bigger local model)
    3. Robust JSON parsing with regex fallback
    4. Returns normalized entities and relations
    """
    
    def __init__(self):
        self.client = None
        self._initialized = False
        
    def initialize(self):
        """Initialize the OpenAI client compatible with Ollama"""
        if self._initialized:
            return
            
        api_key = settings.OPENAI_API_KEY or "ollama"
        base_url = settings.OPENAI_BASE_URL  # For Ollama: http://host.docker.internal:11434/v1
        
        try:
            self.client = OpenAI(api_key=api_key, base_url=base_url)
            self._initialized = True
            logger.info(f"✅ TwoStageEntityExtractor initialized (small_model={SMALL_MODEL_CONFIG['model']}, big_model={BIG_MODEL_CONFIG['model']})")
        except Exception as e:
            logger.error(f"❌ Failed to initialize TwoStageEntityExtractor: {e}")
            raise
    
    def _parse_json_robust(self, output: str) -> Tuple[List[Dict], List[str]]:
        """
        Robust JSON parsing with regex fallback
        Returns: (entities, relations)
        """
        entities = []
        relations = []
        
        # First try: direct parse
        try:
            data = json.loads(output.strip())
            entities = data.get("entities", [])
            relations = data.get("relations", [])
            logger.info(f"✅ Direct JSON parse succeeded: {len(entities)} entities, {len(relations)} relations")
            return entities, relations
        except json.JSONDecodeError:
            logger.warning(f"⚠️ Direct JSON parse failed, trying regex fallback: {output[:100]}...")
        
        # Second try: regex extract entities and relations arrays
        try:
            # Find entities array
            entities_match = re.search(r'"entities"\s*:\s*\[(.*?)\]', output, re.DOTALL)
            # Find relations array
            relations_match = re.search(r'"relations"\s*:\s*\[(.*?)\]', output, re.DOTALL)
            
            entities = []
            if entities_match:
                entities_str = entities_match.group(1)
                # Try to parse each entity object
                # This is simplified fallback - works for simple cases
                entity_matches = re.findall(r'\{.*?\}', entities_str, re.DOTALL)
                for em in entity_matches:
                    try:
                        e = json.loads(em)
                        if "name" in e:
                            entities.append(e)
                    except:
                        pass
            
            relations = []
            if relations_match:
                # Relations are usually strings like "Source TYPE Target"
                # Just extract them as strings
                rel_matches = re.findall(r'"([^"]+)"', relations_match.group(1))
                relations = [r.strip() for r in rel_matches if r.strip()]
            
            if entities or relations:
                logger.info(f"✅ Regex fallback succeeded: {len(entities)} entities, {len(relations)} relations")
            else:
                logger.warning("⚠️ Regex fallback also failed, returning empty")
            
            return entities, relations
            
        except Exception as e:
            logger.error(f"❌ All parsing methods failed: {e}")
            return [], []
    
    def _call_llm(self, prompt: str, config: Dict) -> str:
        """Call LLM with given prompt and config"""
        messages = [
            {"role": "user", "content": prompt}
        ]
        
        response = self.client.chat.completions.create(
            model=config["model"],
            messages=messages,
            temperature=config["temperature"],
            max_tokens=config["max_tokens"],
        )
        
        return response.choices[0].message.content.strip()
    
    def extract(self, text: str, max_retries: int = 3) -> Tuple[List[Dict], List[str]]:
        """
        Main extraction entry point (two-stage with fallback)
        1. Try small model multiple times
        2. If all retries fail, fallback to big model
        Used by router when mode is "small_with_fallback"
        """
        # Stage 1: Small model extraction
        prompt = SMALL_MODEL_PROMPT.format(text=text)
        for i in range(max_retries):
            try:
                output = self._call_llm(prompt, SMALL_MODEL_CONFIG)
                entities, relations = self._parse_json_robust(output)
                if entities or relations:
                    logger.info(f"✅ Small model succeeded on retry {i+1}/{max_retries}")
                    return entities, relations
                logger.warning(f"⚠️ Small model retry {i+1}/{max_retries} got empty result")
            except Exception as e:
                logger.warning(f"⚠️ Small model retry {i+1}/{max_retries} failed: {e}")
        
        logger.info("🔄 Small model failed all retries, falling back to big model")
        
        # Stage 2: Big model fallback
        return self.extract_big_only(text)
    
    def extract_big_only(self, text: str) -> Tuple[List[Dict], List[str]]:
        """
        Direct extraction with big model (no small model attempt)
        Used by router when mode is "big" for complex/knowledge-heavy tasks
        """
        prompt = BIG_MODEL_PROMPT.format(text=text)
        try:
            output = self._call_llm(prompt, BIG_MODEL_CONFIG)
            entities, relations = self._parse_json_robust(output)
            if entities or relations:
                logger.info(f"✅ Big model direct extraction succeeded: {len(entities)} entities, {len(relations)} relations")
            else:
                logger.warning("⚠️ Big model got empty result")
            return entities, relations
        except Exception as e:
            logger.error(f"❌ Big model extraction failed: {e}")
            return [], []
    
    def extract_small_only(self, text: str, max_retries: int = 2) -> Tuple[List[Dict], List[str]]:
        """
        Direct extraction with small model only (no fallback)
        Used by router when mode is "small" for simple queries
        """
        prompt = SMALL_MODEL_PROMPT.format(text=text)
        for i in range(max_retries):
            try:
                output = self._call_llm(prompt, SMALL_MODEL_CONFIG)
                entities, relations = self._parse_json_robust(output)
                if entities or relations:
                    logger.info(f"✅ Small model direct extraction succeeded on retry {i+1}/{max_retries}")
                    return entities, relations
                logger.warning(f"⚠️ Small model retry {i+1}/{max_retries} got empty result")
            except Exception as e:
                logger.warning(f"⚠️ Small model retry {i+1}/{max_retries} failed: {e}")
        
        logger.warning("⚠️ Small model failed all retries, returning empty")
        return [], []
