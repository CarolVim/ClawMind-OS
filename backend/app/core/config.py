"""
ClawMind v2 - Configuration Management
"""
from pydantic_settings import BaseSettings
from typing import Optional, List


class Settings(BaseSettings):
    """Application settings with environment variable support"""
    
    # ==========================================
    # Application Basics
    # ==========================================
    APP_NAME: str = "ClawMind v2"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "production"  # development, staging, production
    
    # ==========================================
    # API Configuration
    # ==========================================
    API_PREFIX: str = "/api/v1"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # Workers
    WORKERS: int = 4
    RELOAD: bool = False
    
    # ==========================================
    # Timeout Configuration
    # ==========================================
    # HTTP Client Timeouts (seconds)
    HTTP_TIMEOUT_CONNECT: float = 10.0
    HTTP_TIMEOUT_READ: float = 30.0
    HTTP_TIMEOUT_TOTAL: float = 60.0
    
    # Database Timeouts (seconds)
    DB_TIMEOUT_CONNECT: float = 10.0
    DB_TIMEOUT_QUERY: float = 30.0
    DB_POOL_SIZE: int = 20
    DB_POOL_RECYCLE: int = 3600
    
    # Cache Timeouts (seconds)
    CACHE_TIMEOUT_DEFAULT: int = 300  # 5 minutes
    CACHE_TIMEOUT_LONG: int = 3600  # 1 hour
    CACHE_TIMEOUT_SHORT: int = 60   # 1 minute
    
    # ==========================================
    # Rate Limiting
    # ==========================================
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_DEFAULT: int = 100  # requests per window
    RATE_LIMIT_WINDOW: int = 60    # window in seconds
    RATE_LIMIT_BURST: int = 20   # burst allowance
    
    # Specific endpoint limits
    RATE_LIMIT_API: int = 1000   # Higher for general API
    RATE_LIMIT_AUTH: int = 10    # Stricter for auth endpoints
    RATE_LIMIT_SEARCH: int = 50  # Moderate for search
    
    # ==========================================
    # CORS Configuration
    # ==========================================
    CORS_ENABLED: bool = True
    CORS_ALLOW_ORIGINS: List[str] = ["*"]
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: List[str] = ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
    CORS_ALLOW_HEADERS: List[str] = ["*"]
    CORS_MAX_AGE: int = 3600
    
    # ==========================================
    # File Upload Configuration
    # ==========================================
    UPLOAD_ENABLED: bool = True
    UPLOAD_MAX_SIZE: int = 10485760  # 10MB in bytes (per file)
    UPLOAD_MAX_FILES_PER_BATCH: int = 200  # maximum files per batch upload (support 100+)
    UPLOAD_MAX_TOTAL_SIZE_PER_BATCH: int = 524288000  # 500MB total per batch (support ~100 x 5MB files)
    UPLOAD_CHUNK_SIZE: int = 1048576  # 1MB chunks
    UPLOAD_ALLOWED_TYPES: List[str] = [
        "text/markdown",
        "text/plain",
        "application/pdf",
        "application/json",
    ]
    UPLOAD_DIR: str = "./uploads"
    
    # ==========================================
    # Neo4j Configuration
    # ==========================================
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "password"
    NEO4J_DATABASE: str = "clawmind"
    NEO4J_MAX_CONNECTIONS: int = 50
    NEO4J_CONNECTION_TIMEOUT: float = 30.0
    
    # ==========================================
    # Redis Configuration
    # ==========================================
    REDIS_ENABLED: bool = False
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: Optional[str] = None
    REDIS_SSL: bool = False
    REDIS_SOCKET_TIMEOUT: float = 5.0
    REDIS_SOCKET_CONNECT_TIMEOUT: float = 5.0
    
    # ==========================================
    # OpenAI / LLM Configuration
    # ==========================================
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4-turbo-preview"
    OPENAI_BASE_URL: Optional[str] = None  # For Ollama: http://localhost:11434/v1
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    OPENAI_MAX_TOKENS: int = 4096
    OPENAI_TEMPERATURE: float = 0.7
    OPENAI_TIMEOUT: float = 60.0
    OPENAI_RETRY_ATTEMPTS: int = 3
    OPENAI_RETRY_DELAY: float = 1.0
    
    # Ollama-specific settings (when using OPENAI_BASE_URL for Ollama)
    OLLAMA_ENABLED: bool = False
    OLLAMA_HOST: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen3:4b"
    OLLAMA_EMBEDDING_MODEL: str = "nomic-embed-text:latest"
    
    # ==========================================
    # Security Configuration
    # ==========================================
    API_KEY: Optional[str] = None
    CLAWMIND_API_KEY: Optional[str] = None
    JWT_SECRET_KEY: Optional[str] = None
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Encryption
    ENCRYPTION_KEY: Optional[str] = None
    ENCRYPTION_ENABLED: bool = False
    
    # Password Policy
    PASSWORD_MIN_LENGTH: int = 8
    PASSWORD_REQUIRE_SPECIAL: bool = True
    PASSWORD_REQUIRE_NUMBER: bool = True
    
    # ==========================================
    # Health Check Configuration
    # ==========================================
    HEALTH_CHECK_ENABLED: bool = True
    HEALTH_CHECK_ENDPOINT: str = "/health"
    HEALTH_CHECK_INTERVAL: int = 30  # seconds
    HEALTH_CHECK_TIMEOUT: float = 5.0
    
    # ==========================================
    # Monitoring & Observability
    # ==========================================
    METRICS_ENABLED: bool = True
    METRICS_ENDPOINT: str = "/metrics"
    TRACING_ENABLED: bool = False
    TRACING_EXPORTER: str = "jaeger"
    TRACING_JAEGER_HOST: str = "localhost"
    TRACING_JAEGER_PORT: int = 6831
    
    # ==========================================
    # Logging Configuration
    # ==========================================
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"  # json, text
    LOG_OUTPUT: str = "stdout"  # stdout, file, both
    LOG_FILE_PATH: Optional[str] = None
    LOG_ROTATION: bool = True
    LOG_MAX_SIZE: int = 104857600  # 100MB
    LOG_MAX_BACKUPS: int = 5
    LOG_REQUEST_ID_ENABLED: bool = True
    
    # ==========================================
    # Pagination & Query Defaults
    # ==========================================
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100
    DEFAULT_SORT_FIELD: str = "created_at"
    DEFAULT_SORT_ORDER: str = "desc"
    
    # ==========================================
    # Queue & Background Jobs
    # ==========================================
    QUEUE_ENABLED: bool = False
    QUEUE_BACKEND: str = "redis"  # redis, sqs, rabbitmq
    QUEUE_WORKERS: int = 2
    QUEUE_MAX_RETRIES: int = 3
    QUEUE_RETRY_DELAY: int = 60  # seconds
    
    # ==========================================
    # Notification Settings
    # ==========================================
    NOTIFICATION_ENABLED: bool = False
    NOTIFICATION_CHANNELS: List[str] = []  # email, slack, webhook
    NOTIFICATION_EMAIL_SMTP_HOST: Optional[str] = None
    NOTIFICATION_EMAIL_SMTP_PORT: int = 587
    NOTIFICATION_EMAIL_USER: Optional[str] = None
    NOTIFICATION_EMAIL_PASSWORD: Optional[str] = None
    NOTIFICATION_SLACK_WEBHOOK: Optional[str] = None

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Dependency injection for settings"""
    return settings