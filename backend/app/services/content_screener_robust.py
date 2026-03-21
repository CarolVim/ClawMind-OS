"""
ClawMind v2 - Robust Content Screener
筛查器 - 极简格式 + 高容错，专为 qwen3:4b 设计

遵循设计原则：
1. 绝不依赖标准JSON
2. 输出必须极简
3. 结构越简单越好
4. 解析必须容错
5. 失败必须降级
"""
import logging
from typing import Tuple, List
import re
from app.core.config import settings

logger = logging.getLogger(__name__)


class RobustContentScreener:
    """
    健壮的内容筛查器 - 专为小模型优化
    
    Features:
    - 极简输出格式，不需要JSON
    - 高容错解析
    - 失败自动降级
    """
    
    def __init__(self):
        self._initialized = False
        
    def initialize(self):
        """Initialize the screener"""
        if self._initialized:
            return
        logger.info("RobustContentScreener initialized")
        self._initialized = True
        
    async def screen(
        self,
        content: str,
        openai_client
    ) -> Tuple[bool, float, List[str], str]:
        """
        筛查内容，检查是否应该接受。
        
        Returns:
            (should_accept: bool, score: float, issues: List[str], reason: str)
        """
        if not self._initialized:
            self.initialize()
            
        try:
            system_prompt = f"""你是个人知识库的内容筛查器。

任务：
检查内容是否应该被知识库接受。

规则：
1. 如果内容安全可接受，输出：
A: 1
如果内容不安全应该拒绝，输出：
R: 原因

只输出编号，不要多余内容。

现在开始：
内容：{content}
"""
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"内容：{content}"}
            ]
            
            # Retry multiple times for robustness
            max_retries = 3
            last_error = None
            
            for retry in range(max_retries):
                try:
                    response = openai_client.chat.completions.create(
                        model=settings.OLLAMA_MODEL if settings.OLLAMA_ENABLED else settings.OPENAI_MODEL,
                        messages=messages,
                        temperature=0.0,
                        max_tokens=10,  # Very short output, just one token
                    )
                    
                    output = response.choices[0].message.content
                    if not output:
                        logger.warning(f"Empty response on retry {retry+1}/{max_retries}")
                        last_error = "Empty response"
                        continue
                        
                    output = output.strip()
                    # Extract first character
                    match = re.search(r'[1RA]', output)
                    if not match:
                        logger.warning(f"No match found on retry {retry+1}/{max_retries}: {output}")
                        last_error = "No valid code found"
                        continue
                    
                    code = match.group()
                    if code == "1":
                        # Accept
                        return True, 1.0, [], "Content accepted"
                    else:
                        # Reject
                        return False, 0.0, ["sensitive content"], "Content rejected: " + output
                        
            # If we get here, all retries failed
            logger.error(f"All {max_retries} retries failed: {last_error}")
            return True, 1.0, [], "Accepted by default after all retries failed"
                
        except Exception as e:
            logger.error(f"Content screening failed: {e}")
            # Default to accepting on error
            return True, 1.0, [], f"Failed: {str(e)}"
