"""
ClawMind v2 - Robust Content Classifier
分类器 - 极简格式 + 高容错，专为 qwen3:4b 设计

遵循设计原则：
1. 绝不依赖标准JSON
2. 输出必须单行
3. 结构越简单越好
4. 解析必须容错
5. 失败必须降级
"""
import logging
from typing import List, Tuple
import re
from app.core.config import settings

logger = logging.getLogger(__name__)


# Default predefined categories (index 1-6)
DEFAULT_CATEGORIES = [
    {
        "id": "1",
        "name": "工作/项目",
        "description": "工作相关讨论、项目开发、任务安排、技术讨论"
    },
    {
        "id": "2",
        "name": "问题/错误",
        "description": "遇到的问题、错误记录、解决方案"
    },
    {
        "id": "3",
        "name": "学习/笔记",
        "description": "学习笔记、知识整理、课程内容、技能提升"
    },
    {
        "id": "4",
        "name": "生活/日常",
        "description": "日常生活记录、个人思考、兴趣爱好"
    },
    {
        "id": "5",
        "name": "计划/目标",
        "description": "长期计划、短期目标、待办事项"
    },
    {
        "id": "6",
        "name": "想法/灵感",
        "description": "随机灵感、创意想法"
    },
]


class RobustContentClassifier:
    """
    健壮的内容分类器 - 专为小模型优化
    
    Features:
    - 极简输出格式，不要JSON，提高稳定性
    - 高容错解析
    - 失败自动降级
    """
    
    def __init__(self):
        self.categories = DEFAULT_CATEGORIES
        self._initialized = False
        
    def initialize(self):
        """Initialize the classifier"""
        if self._initialized:
            return
        logger.info(f"RobustContentClassifier initialized with {len(self.categories)} categories")
        self._initialized = True
        
    def _build_system_prompt(self) -> str:
        """Build the optimized system prompt"""
        categories_text = "\n".join([
            f"{cat['id']}. {cat['name']}: {cat['description']}" 
            for cat in self.categories
        ])
        
        return f"""你是一个个人知识库的内容分类器。

任务：
把给定内容分类到下面恰好一个分类：
{categories_text}

规则：
1. 只输出分类编号，例如：
C: 1
2. 不要解释，不要额外文字
3. 如果不确定，输出：
C: 0

现在开始：
文本：{{text}}
"""
        
    async def classify(
        self, 
        content: str,
        openai_client
    ) -> Tuple[str, float]:
        """
        Classify content with robust parsing.
        Returns: (category_name, confidence)
        """
        if not self._initialized:
            self.initialize()
            
        try:
            system_prompt = self._build_system_prompt()
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"文本：{content}"}
            ]
            
            # Try multiple times for robustness
            max_retries = 3
            last_error = None
            
            for retry in range(max_retries):
                try:
                    response = openai_client.chat.completions.create(
                        model=settings.OLLAMA_MODEL if settings.OLLAMA_ENABLED else settings.OPENAI_MODEL,
                        messages=messages,
                        temperature=0.0,
                        max_tokens=10,  # 只需要输出一个数字，非常短！
                    )
                    
                    output = response.choices[0].message.content
                    if not output:
                        logger.warning(f"Empty response on retry {retry+1}/{max_retries}")
                        last_error = "Empty response"
                        continue
                        
                    output = output.strip()
                    # Extract number
                    match = re.search(r'\d+', output)
                    if not match:
                        logger.warning(f"No number found in output: {output}")
                        last_error = "No number found"
                        continue
                        
                    category_id = match.group()
                    # Look up category
                    for cat in self.categories:
                        if cat["id"] == category_id:
                            logger.info(f"Classified as '{cat['name']}' (confidence: {1.0 - retry*0.2:.2f})")
                            return cat["name"], 1.0 - retry*0.2
                            
                    logger.warning(f"Failed all {max_retries} retries: {last_error}")
                    return "未分类", 0.0
                    
        except Exception as e:
            logger.error(f"Classification failed: {e}")
            return "未分类", 0.0
