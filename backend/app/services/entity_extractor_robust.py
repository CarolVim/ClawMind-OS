"""
ClawMind v2 - Robust Entity Extractor
实体提取器 - 极简格式 + 容错解析，专为 qwen3:4b 优化

遵循设计原则：
1. 不依赖JSON
2. 极简输出格式
3. 解析必须容错
4. 失败必须降级
"""
import logging
from typing import List
import re
from app.core.config import settings

logger = logging.getLogger(__name__)


class RobustEntityExtractor:
    """
    健壮的实体提取器 - 专为小模型优化
    
    特性：
    - 极简输出：E: 实体1|实体2|实体3 → 直接分割，不需要JSON
    - 如果没有实体输出 E: NONE
    - 高容错解析
    - 失败自动降级
    """
    
    def __init__(self):
        self._initialized = False
        logger.info("RobustEntityExtractor initialized")
        self._initialized = True
        
    async def extract(
        self,
        text: str,
        openai_client
    ) -> List[str]:
        """
        从文本提取实体，使用健壮解析
        
        Returns:
            List[entity names]
        """
        if not self._initialized:
            self.initialize()
            
        try:
            system_prompt = f"""你是知识图谱实体提取器。

任务：
从给定文本提取实体，人名、组织、技术、概念、地点。

规则：
1. 输出格式：
E: 实体名称|另一个实体|第三个实体
2. 不要解释，不要额外文字
3. 如果没有实体，输出：
E: NONE
4. 不要markdown，不要code block，直接输出

现在开始：
文本：{text}
"""
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"文本：{text}"}
            ]
            
            max_retries = 2
            last_error = None
            
            for retry in range(max_retries):
                try:
                    response = openai_client.chat.completions.create(
                        model=settings.OLLAMA_MODEL if settings.OLLAMA_ENABLED else settings.OPENAI_MODEL,
                        messages=messages,
                        temperature=0.1,
                        max_tokens=50,  # 只需要很短输出
                    )
                    
                    output = response.choices[0].message.content
                    if not output:
                        logger.warning(f"Empty output on retry {retry+1}/{max_retries}")
                        last_error = "Empty output"
                        continue
                        
                    output = output.strip()
                    
                    # Parse with regex
                    if output.startswith("E: "):
                        output = output[3:]
                    elif output.startswith("E:"):
                        output = output[2:]
                        
                    if output == "NONE":
                        logger.debug("No entities extracted")
                        return []
                        
                    # Split by |
                    entities = [e.strip() for e in output.split("|") if e.strip()]
                    
                    # Filter out empty
                    entities = [e for e in entities if e]
                    
                    logger.info(f"Extracted {len(entities)} entities")
                    return entities
                    
        except Exception as e:
            logger.error(f"Entity extraction failed: {e}")
            return []
            
        # All retries failed
        logger.error(f"All {max_retries} retries failed: {last_error}")
        return []
