#!/usr/bin/env python3
"""
ClawMind v2 - Development Server Starter
Usage: python start.py [--reload]
"""
import sys
import uvicorn
from app.core.config import settings

def main():
    reload = "--reload" in sys.argv
    
    print(f"""
╔══════════════════════════════════════════════════╗
║  {settings.APP_NAME} v{settings.APP_VERSION}                    ║
╠══════════════════════════════════════════════════╣
║  🚀 API: http://{settings.HOST}:{settings.PORT}              ║
║  📚 Docs: http://{settings.HOST}:{settings.PORT}/docs     ║
║  💊 Health: http://{settings.HOST}:{settings.PORT}/health   ║
╚══════════════════════════════════════════════════╝
    """)
    
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=reload,
        log_level="info",
        access_log=True
    )

if __name__ == "__main__":
    main()
