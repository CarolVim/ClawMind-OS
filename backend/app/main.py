"""
ClawMind v2 - FastAPI Application Entry Point
"""
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import logging
import sys
import time
from datetime import datetime

from app.core.config import settings
from app.core.exceptions import ClawMindException, exception_to_http_response
from app.services.neo4j_service import Neo4jService
from app.api import ingest, query

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper()),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


# ============= Application State =============

class AppState:
    """Shared application state"""
    def __init__(self):
        self.neo4j_service: Neo4jService = None
        self.startup_time: float = None
        self.initialized: bool = False

app_state = AppState()


# ============= Lifespan Manager =============

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # ===== STARTUP =====
    # Only run full initialization once - avoid duplicate reports on restart/reload
    if not app_state.initialized:
        logger.info("=" * 50)
        logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
        logger.info("=" * 50)
        
        try:
            # Record startup time
            app_state.startup_time = time.time()
            
            # Initialize Neo4j service
            logger.info("Initializing Neo4j service...")
            app_state.neo4j_service = Neo4jService()
            await app_state.neo4j_service.initialize()
            logger.info("✅ Neo4j service initialized")
            
            # Mark as initialized - this prevents duplicate reports
            app_state.initialized = True
            
            logger.info("=" * 50)
            logger.info("🚀 Application startup complete!")
            logger.info(f"📡 API: http://{settings.HOST}:{settings.PORT}")
            logger.info(f"📚 Docs: http://{settings.HOST}:{settings.PORT}/docs")
            logger.info("=" * 50)
            
        except Exception as e:
            logger.error(f"❌ Startup failed: {e}", exc_info=True)
            # Don't raise - let the app start so health check can report failure
            app_state.initialized = False
    else:
        logger.debug("⏭️  Application already initialized, skipping duplicate startup流程")
    
    yield  # Application runs here
    
    # ===== SHUTDOWN =====
    logger.info("=" * 50)
    logger.info("Shutting down application...")
    logger.info("=" * 50)
    
    try:
        # Close Neo4j connection
        if app_state.neo4j_service:
            await app_state.neo4j_service.close()
            logger.info("✅ Neo4j connection closed")
        
        # Calculate uptime
        if app_state.startup_time:
            uptime = time.time() - app_state.startup_time
            logger.info(f"⏱️  Uptime: {uptime:.2f} seconds")
        
        logger.info("=" * 50)
        logger.info("👋 Application shutdown complete")
        logger.info("=" * 50)
        
    except Exception as e:
        logger.error(f"❌ Shutdown error: {e}", exc_info=True)


# ============= Create FastAPI App =============

from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

def create_app() -> FastAPI:
    """Application factory"""
    
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="""
        # ClawMind v2 - Knowledge Graph Service
        
        Real-time knowledge graph engine for AI agents.
        
        ## Features
        
        - **Ingest**: Push content from any source (OpenClaw, API, Webhook)
        - **Extract**: Automatic entity and relation extraction
        - **Store**: Neo4j graph database with vector support
        - **Query**: Semantic and graph-based search
        
        ## Architecture
        
        ```
        OpenClaw → POST /v1/ingest → FastAPI → Neo4j
                              ↓
                        GET /v1/query
                              ↓
                        Knowledge Graph
        ```
        """,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )
    
    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Mount static files for web UI
    import os
    static_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'static')
    if os.path.exists(static_dir):
        app.mount("/static", StaticFiles(directory=static_dir), name="static")
    
    # Exception handlers
    @app.exception_handler(ClawMindException)
    async def handle_clawmind_exception(request: Request, exc: ClawMindException):
        """Handle custom ClawMind exceptions"""
        http_exc = exception_to_http_response(exc)
        return JSONResponse(
            status_code=http_exc.status_code,
            content=http_exc.detail
        )
    
    @app.exception_handler(Exception)
    async def handle_generic_exception(request: Request, exc: Exception):
        """Handle unhandled exceptions"""
        logger.error(f"Unhandled exception: {exc}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={
                "error": "INTERNAL_ERROR",
                "message": "An unexpected error occurred",
                "details": {"type": type(exc).__name__}
            }
        )
    
    # Request timing middleware
    @app.middleware("http")
    async def add_request_timing(request: Request, call_next):
        start_time = time.time()
        response = await call_next(request)
        process_time = time.time() - start_time
        response.headers["X-Process-Time"] = str(process_time)
        return response
    
    # Include routers - order matters! More specific routes first
    # video-ingest needs to come before generic ingest/{id} to avoid matching error
    from app.api.ingest import router as ingest_router
    from app.api.query import router as query_router
    from app.api.route import router as route_router
    from app.api.feishu_monitor import router as feishu_monitor_router
    from app.api.extract import router as extract_router
    from app.api.video import router as video_router
    from app.api.energy import router as energy_router
    app.include_router(video_router, prefix=settings.API_PREFIX, tags=["video-ingest"])
    app.include_router(extract_router, prefix=settings.API_PREFIX, tags=["extraction"])
    app.include_router(route_router, prefix=settings.API_PREFIX, tags=["query-routing"])
    app.include_router(feishu_monitor_router, prefix=settings.API_PREFIX, tags=["feishu-monitor"])
    app.include_router(energy_router, prefix=settings.API_PREFIX, tags=["energy-model"])
    app.include_router(query_router, prefix=settings.API_PREFIX, tags=["query"])
    app.include_router(ingest_router, prefix=settings.API_PREFIX, tags=["ingest"])
    
    return app


# ============= Main Entry Point =============

app = create_app()


# ============= Health Check =============

@app.get("/health", tags=["health"])
async def health_check():
    """
    Health check endpoint.
    
    Returns:
        Health status and component information
    """
    components = {}
    
    # Check Neo4j
    try:
        if app_state.neo4j_service and app_state.neo4j_service._initialized:
            try:
                result = app_state.neo4j_service.run_query("RETURN 1 as test")
                # Check if we're using fallback local
                if hasattr(app_state.neo4j_service, '_using_fallback') and app_state.neo4j_service._using_fallback:
                    database = "clawmind (fallback local)"
                else:
                    database = settings.NEO4J_DATABASE
                    
                components["neo4j"] = {
                    "status": "connected",
                    "database": database
                }
            except Exception as e:
                # If connection is dead (Neo4j Aura idle disconnect), try to reconnect
                if "Failed to read from defunct connection" in str(e) or "ServiceUnavailable" in str(e):
                    logger.warning("Neo4j connection dead, attempting reconnect...")
                    try:
                        # Close old connection
                        if app_state.neo4j_service._driver:
                            app_state.neo4j_service._driver.close()
                            app_state.neo4j_service._driver = None
                        app_state.neo4j_service._initialized = False
                        
                        # Reconnect (will auto fallback to local if needed)
                        import asyncio
                        asyncio.run(app_state.neo4j_service.initialize())
                        
                        # Test again
                        result = app_state.neo4j_service.run_query("RETURN 1 as test")
                        # Check if we're using fallback local
                        if hasattr(app_state.neo4j_service, '_using_fallback') and app_state.neo4j_service._using_fallback:
                            database = "clawmind (fallback local)"
                        else:
                            database = settings.NEO4J_DATABASE
                            
                        components["neo4j"] = {
                            "status": "connected",
                            "database": database,
                            "reconnected": True
                        }
                        logger.debug("✅ Neo4j reconnect successful on health check")
                    except Exception as reconnect_error:
                        components["neo4j"] = {
                            "status": "error",
                            "error": f"Reconnect failed: {str(reconnect_error)}"
                        }
                else:
                    components["neo4j"] = {
                        "status": "error",
                        "error": str(e)
                    }
        else:
            components["neo4j"] = {
                "status": "disconnected",
                "error": "Service not initialized"
            }
    except Exception as e:
        components["neo4j"] = {
            "status": "error",
            "error": str(e)
        }
    
    # Overall status
    all_healthy = all(
        comp.get("status") == "connected" 
        for comp in components.values()
    )
    
    return {
        "status": "healthy" if all_healthy else "degraded",
        "version": settings.APP_VERSION,
        "components": components,
        "initialized": app_state.initialized,
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/", tags=["root"])
async def root():
    """Root endpoint - serve web UI"""
    import os
    index_path = os.path.join(os.path.dirname(__file__), '..', '..', 'static', 'index.html')
    if os.path.exists(index_path):
        return FileResponse(index_path)
    else:
        return {
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "description": "Knowledge graph service for AI agents",
            "docs": "/docs",
            "health": "/health"
        }
