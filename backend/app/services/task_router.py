"""
ClawMind v2 - Task Router (Scheduler)
🧭 This is the brain of the system: decides whether to use small model or big model

Architecture:
- Simple queries → small model (fast, cheap)
- Complex queries → big model (more capable)
- Unknown → small_with_fallback (small first, fallback to big if fails)

Rules:
1. short text + simple query → small
2. long text + knowledge-heavy → big
3. default → small_with_fallback
"""
import re
import logging
from typing import Tuple, List
from app.core.config import settings

logger = logging.getLogger(__name__)


class TaskRouter:
    """
    Task Router decides which model to use for the current task
    """
    
    def __init__(self):
        # Thresholds
        self.short_text_threshold = 100  # characters
        self.complex_keywords = [
            "复杂", "困难", "高级", "架构", "设计", "优化", "重构",
            "debug", "错误", "问题", "help", "help me", "explain",
            "architecture", "design", "optimize", "refactor", "error",
            "problem", "why", "how", "what is", "explain"
        ]
        self.simple_keywords = [
            "搜索", "查找", "找一下", "remember", "search", "find",
            "query", "lookup", "记忆", "回忆"
        ]
        
    def is_simple_query(self, text: str) -> bool:
        """
        Determine if this is a simple query that small model can handle
        """
        text_lower = text.lower()
        
        # If contains complex keywords, it's not simple
        for keyword in self.complex_keywords:
            if keyword in text_lower:
                return False
        
        # If it's short, it's probably simple
        if len(text) < self.short_text_threshold:
            return True
            
        # If it contains search keywords, it's simple
        for keyword in self.simple_keywords:
            if keyword in text_lower:
                return True
                
        # Default to not simple for longer text
        return False
        
    def is_knowledge_heavy(self, text: str) -> bool:
        """
        Determine if this is a knowledge-heavy query that needs big model
        """
        text_lower = text.lower()
        
        # If contains complex keywords, definitely knowledge-heavy
        for keyword in self.complex_keywords:
            if keyword in text_lower:
                return True
                
        # Long text is more likely knowledge-heavy
        if len(text) > 300:
            return True
            
        return False
        
    def route(self, text: str) -> Tuple[str, str]:
        """
        Route the task to appropriate model
        
        Returns:
            (model_type, reason) where model_type is:
            - "small" → use small model directly
            - "big" → use big model directly
            - "small_with_fallback" → try small first, fallback to big if fails
        """
        if self.is_simple_query(text):
            logger.info(f"[Router] Routing to small model (simple query, length={len(text)})")
            return "small", f"Simple query (length={len(text)})"
            
        if self.is_knowledge_heavy(text):
            logger.info(f"[Router] Routing to big model (knowledge-heavy, length={len(text)})")
            return "big", f"Knowledge-heavy query (length={len(text)})"
            
        # Default: small with fallback
        logger.info(f"[Router] Routing to small with fallback (uncertain, length={len(text)})")
        return "small_with_fallback", f"Uncertain query (length={len(text)}), fallback enabled"
        
    def extract_entities_from_query(self, text: str) -> List[str]:
        """
        Extract potential entity names from query for graph search enhancement
        This is a simple heuristic extraction - for better results use full extractor
        """
        # Simple: extract sequences of Chinese characters or English words
        # that look like proper nouns (technical terms, project names, etc)
        
        entities = []
        
        # Extract Chinese character sequences
        chinese_sequences = re.findall(r'[\u4e00-\u9fff]{2,}', text)
        entities.extend(chinese_sequences)
        
        # Extract capitalized English words
        capitalized = re.findall(r'[A-Z][a-z]+', text)
        entities.extend(capitalized)
        
        # Remove duplicates and filter short ones
        entities = list(set([e.strip() for e in entities if len(e.strip()) >= 2]))
        
        # Return top candidates (max 5)
        return entities[:5]
