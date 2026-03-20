"""
ClawMind v2 - Custom Exceptions
"""
from fastapi import HTTPException
from typing import Optional, Any, Dict


class ClawMindException(Exception):
    """Base exception for ClawMind"""
    
    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        details: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(self.message)


class ValidationException(ClawMindException):
    """Input validation error"""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            details=details
        )


class GraphDatabaseException(ClawMindException):
    """Neo4j database error"""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="GRAPH_DATABASE_ERROR",
            details=details
        )


class EntityExtractionException(ClawMindException):
    """NLP/LLM entity extraction error"""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="ENTITY_EXTRACTION_ERROR",
            details=details
        )


class AuthenticationException(ClawMindException):
    """API authentication error"""
    
    def __init__(self, message: str = "Authentication failed"):
        super().__init__(
            message=message,
            code="AUTHENTICATION_ERROR"
        )


class RateLimitException(ClawMindException):
    """Rate limit exceeded"""
    
    def __init__(self, message: str = "Rate limit exceeded", retry_after: int = 60):
        super().__init__(
            message=message,
            code="RATE_LIMIT_ERROR",
            details={"retry_after": retry_after}
        )


def exception_to_http_response(exc: ClawMindException) -> HTTPException:
    """Convert internal exception to FastAPI HTTPException"""
    
    status_code_map = {
        "VALIDATION_ERROR": 400,
        "AUTHENTICATION_ERROR": 401,
        "RATE_LIMIT_ERROR": 429,
        "GRAPH_DATABASE_ERROR": 503,
        "ENTITY_EXTRACTION_ERROR": 502,
        "INTERNAL_ERROR": 500,
    }
    
    return HTTPException(
        status_code=status_code_map.get(exc.code, 500),
        detail={
            "error": exc.code,
            "message": exc.message,
            "details": exc.details
        }
    )
