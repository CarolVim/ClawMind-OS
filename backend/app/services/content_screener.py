"""
ClawMind v2 - Content Screener
Automatic content screening and filtering for personal knowledge base.

Uses local Ollama LLM to detect:
- Sensitive content
- Spam/duplicate content
- Low-quality content that shouldn't be in the knowledge base
"""
import logging
from typing import Dict, List, Optional, Tuple
from app.core.config import settings

logger = logging.getLogger(__name__)


class ContentScreener:
    """
    Automatic content screening and filtering.
    
    Features:
    - Detect sensitive content (personal info, credentials, sensitive topics)
    - Detect spam/advertising content
    - Detect low-quality/empty content
    - Detect duplicate content (via semantic similarity)
    """
    
    _SYSTEM_PROMPT = """Role: Content Security Screener for personal knowledge base.

Task: Analyze the given content and check if it should be accepted into the knowledge base.

Check for these issues:
1. Sensitive content: credentials, API keys, passwords, personal identifiable information, private contact info
2. Spam/advertising: unsolicited advertisements, promotions, spam
3. Low quality: empty content, gibberish, meaningless text, repeated text
4. Harmful content: malware links, phishing, harmful instructions

⚠️ CRITICAL INSTRUCTION:
YOU MUST OUTPUT ONLY A VALID JSON OBJECT.
DO NOT ADD ANY EXPLANATION, COMMENTS, OR ANY OTHER TEXT.
DO NOT USE MARKDOWN BACKTICKS OR CODE BLOCKS.
JUST PURE RAW JSON.

JSON FORMAT:
{
  "should_accept": true/false,
  "score": 0.0-1.0 (1.0 = completely safe, 0.0 = completely reject),
  "issues": [list of issue types detected],
  "reason": "short explanation"
}

RULES:
- Accept normal content (most content should be accepted)
- Reject only when clearly unsafe or low quality
- score = confidence that content is acceptable (higher = safer)
- ABSOLUTELY NO TEXT BEFORE OR AFTER THE JSON"""

    def __init__(self):
        self._initialized = False
        
    def initialize(self):
        """Initialize the screener"""
        if self._initialized:
            return
        logger.info("Content Screener initialized")
        self._initialized = True
        
    async def screen(
        self,
        content: str,
        openai_client
    ) -> Tuple[bool, float, List[str], str]:
        """
        Screen content for safety and quality.
        
        Args:
            content: Content to screen
            openai_client: Initialized OpenAI client (compatible with Ollama)
            
        Returns:
            Tuple of (should_accept: bool, score: float, issues: List[str], reason: str)
        """
        if not self._initialized:
            self.initialize()
            
        try:
            messages = [
                {"role": "system", "content": self._SYSTEM_PROMPT},
                {"role": "user", "content": f"Content to screen:\\n{content}"}
            ]
            
            response = openai_client.chat.completions.create(
                model=settings.OLLAMA_MODEL if settings.OLLAMA_ENABLED else settings.OPENAI_MODEL,
                messages=messages,
                temperature=0.0,
                max_tokens=200,
            )
            
            result_text = response.choices[0].message.content.strip()
            logger.debug(f"Screening result: {result_text}")
            
            # Parse JSON output
            import json
            import re
            try:
                # Clean up markdown backticks
                if result_text.startswith("```json"):
                    result_text = result_text[7:-3].strip()
                elif result_text.startswith("```"):
                    result_text = result_text[3:-3].strip()
                    
                result = None
                try:
                    result = json.loads(result_text)
                except json.JSONDecodeError:
                    # If direct parse fails, extract JSON block from text
                    logger.warning(f"Direct JSON parse failed for screening, trying extraction: {result_text[:100]}...")
                    matches = re.findall(r'\{[\s\S]*\}', result_text)
                    if matches:
                        match = max(matches, key=len)
                        result = json.loads(match)
                        logger.info("✅ Successfully extracted JSON from screening output")
                
                if result is None:
                    raise json.JSONDecodeError("No valid JSON found", result_text, 0)
                
                should_accept = result.get("should_accept", True)
                score = float(result.get("score", 1.0))
                issues = result.get("issues", [])
                reason = result.get("reason", "")
                
                if not should_accept:
                    logger.info(f"Content rejected: {issues} - {reason}")
                else:
                    logger.debug(f"Content accepted, score: {score:.2f}")
                    
                return should_accept, score, issues, reason
                
            except json.JSONDecodeError as e:
                logger.warning(f"Failed to parse screening result: {e}, output: {result_text}")
                # Default to accepting if parsing fails
                return True, 0.5, [], "Parsing failed, accepted by default"
                
        except Exception as e:
            logger.error(f"Screening failed: {e}", exc_info=True)
            # Default to accepting on error
            return True, 0.5, [], f"Screening error: {str(e)}"
