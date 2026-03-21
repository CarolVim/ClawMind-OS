"""
ClawMind v2 - Content Classifier
Automatic semantic classification for knowledge base organization.

Uses local Ollama LLM to classify content into predefined or auto-discovered categories.
"""
import logging
from typing import Dict, List, Optional, Tuple
from app.core.config import settings
from app.services.ollama_embedding import OllamaEmbeddingService

logger = logging.getLogger(__name__)


# Default predefined categories for common use cases
DEFAULT_CATEGORIES = [
    {
        "name": "工作/项目",
        "description": "工作相关讨论、项目开发、任务安排、技术讨论"
    },
    {
        "name": "学习/笔记",
        "description": "学习笔记、知识整理、课程内容、技能提升"
    },
    {
        "name": "生活/日常",
        "description": "日常生活记录、个人思考、兴趣爱好"
    },
    {
        "name": "计划/目标",
        "description": "长期计划、短期目标、待办事项"
    },
    {
        "name": "想法/灵感",
        "description": "随机灵感、创意想法、 brainstorming"
    },
    {
        "name": "问题/错误",
        "description": "遇到的问题、错误记录、解决方案"
    },
]


class ContentClassifier:
    """
    Automatic content classifier using Ollama LLM.
    
    Features:
    - Classify content into predefined categories
    - Auto-detect if content doesn't fit any category
    - Returns category with confidence score
    """
    
    def __init__(self):
        self.categories = DEFAULT_CATEGORIES
        self._system_prompt = self._build_system_prompt()
        self._initialized = False
        
    def initialize(self):
        """Initialize the classifier"""
        if self._initialized:
            return
        logger.info(f"ContentClassifier initialized with {len(self.categories)} default categories")
        self._initialized = True
        
    def _build_system_prompt(self) -> str:
        """Build the optimized classification prompt - simplified for qwen model compatibility"""
        categories_text = "\n".join([
            f"{i+1}. {cat['name']}: {cat['description']}" 
            for i, cat in enumerate(self.categories)
        ])
        
        return f"""### 任务

你是一个个人知识库的内容分类器。
请把给定内容分类到下面恰好一个分类中：
{categories_text}

### 输出格式

请直接输出 JSON，不要说废话。JSON 格式：
{{
  "category": "分类名称",
  "confidence": 0.0-1.0,
  "reason": "一句话解释"
}}

### 规则
- confidence: 0.0 = 完全不确定，1.0 = 完全确定
- 只选一个分类
- 直接输出 JSON，不要任何其他内容，不要 Markdown，不要代码块
"""
    
    async def classify(
        self, 
        content: str,
        openai_client
    ) -> Tuple[str, float, str]:
        """
        Classify content using LLM.
        
        Args:
            content: Content to classify
            openai_client: Initialized OpenAI client (compatible with Ollama)
            
        Returns:
            Tuple of (category_name, confidence, reason)
        """
        if not self._initialized:
            self.initialize()
            
        try:
            messages = [
                {"role": "system", "content": self._system_prompt},
                {"role": "user", "content": f"Content to classify:\\n{content}"}
            ]
            
            # Try multiple times in case of empty response
            max_retries = 3
            last_error = None
            
            for retry in range(max_retries):
                response = openai_client.chat.completions.create(
                    model=settings.OLLAMA_MODEL if settings.OLLAMA_ENABLED else settings.OPENAI_MODEL,
                    messages=messages,
                    temperature=0.1,
                    max_tokens=200,
                )
                
                result_text = response.choices[0].message.content
                if result_text is None:
                    result_text = ""
                result_text = result_text.strip()
                logger.debug(f"Classification result: {result_text}")
                
                if not result_text:
                    logger.warning(f"Empty response on retry {retry+1}/{max_retries}")
                    last_error = "Empty response from LLM"
                    continue
                
                # Parse JSON output
                import json
                try:
                    # Clean up in case there's markdown backticks
                    if result_text.startswith("```json"):
                        result_text = result_text[7:-3]
                    elif result_text.startswith("```"):
                        result_text = result_text[3:-3]
                        
                    result = json.loads(result_text)
                    category = result.get("category", "未分类")
                    confidence = float(result.get("confidence", 0.5))
                    reason = result.get("reason", "")
                    
                    logger.info(f"Classified content as '{category}' with confidence {confidence:.2f}")
                    return category, confidence, reason
                    
                except json.JSONDecodeError as e:
                    logger.warning(f"Failed to parse classification result on retry {retry+1}/{max_retries}: {e}, output: {result_text}")
                    last_error = str(e)
                    continue
                    
            # If we get here, all retries failed
            logger.error(f"All {max_retries} retries failed: {last_error}")
            return "未分类", 0.0, f"All retries failed: {last_error}"
            
        except Exception as e:
            logger.error(f"Classification failed: {e}", exc_info=True)
            return "未分类", 0.0, str(e)
