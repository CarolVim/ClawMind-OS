"""
ClawMind v2 - Video Ingest API Routes
POST /v1/ingest/video - Extract text from video URL and ingest into knowledge graph
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from typing import Dict, Any
import logging
from datetime import datetime

from app.models.schemas import (
    IngestResponse, IngestRequest, ProcessingStatus, IngestSource
)
from app.services.ingest_service import IngestService
from app.services.neo4j_service import Neo4jService
from app.services.video_extractor import VideoExtractor
from app.core.exceptions import ValidationException

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/ingest/video", tags=["video-ingest"])


# ============= Dependencies =============

async def get_neo4j_service():
    """Dependency: Get Neo4j service instance"""
    from app.main import app_state
    if not hasattr(app_state, 'neo4j_service'):
        raise HTTPException(status_code=503, detail="Neo4j service not initialized")
    return app_state.neo4j_service


async def get_video_extractor() -> VideoExtractor:
    """Dependency: Get VideoExtractor instance (singleton)"""
    global _video_extractor_instance
    if '_video_extractor_instance' not in globals():
        _video_extractor_instance = VideoExtractor()
        _video_extractor_instance.initialize()
        
    extractor = _video_extractor_instance
    if not extractor.is_available():
        raise HTTPException(
            status_code=501, 
            detail="Video extractor not available. Missing dependencies: yt-dlp/ffmpeg required."
        )
    return extractor


async def get_ingest_service(
    neo4j_service: Neo4jService = Depends(get_neo4j_service)
) -> IngestService:
    """Dependency: Get Ingest service instance"""
    import os
    from app.core.config import settings
    use_llm = False
    if settings.OLLAMA_ENABLED:
        use_llm = True
    else:
        use_llm = bool(os.getenv('OPENAI_API_KEY') and os.getenv('OPENAI_API_KEY').startswith('sk-'))
    service = IngestService(neo4j_service, use_llm)
    await service.initialize()
    return service


# ============= Routes =============

class VideoIngestRequest:
    """Request schema for video ingest"""
    url: str
    source: IngestSource = IngestSource.IMPORT
    session_id: str = None
    user_id: str = None


from pydantic import BaseModel

class VideoIngestRequest(BaseModel):
    url: str
    source: IngestSource = IngestSource.IMPORT
    session_id: str = None
    user_id: str = None


@router.post(
    "",
    response_model=IngestResponse,
    status_code=202,
    summary="Ingest video content (extract text from URL)",
    description="""
    Extract text content from a video URL and ingest into knowledge graph.
    
    Workflow:
    1. Download audio track from video URL using yt-dlp
    2. Extract text (subtitles available → Whisper speech-to-text
    3. Ingest extracted text into knowledge graph
    4. Return ingest result
    
    Supports: YouTube, direct MP4/WebM, any public video URL
    """
)
async def ingest_video(
    request: VideoIngestRequest,
    background_tasks: BackgroundTasks,
    ingest_service: IngestService = Depends(get_ingest_service),
    video_extractor: VideoExtractor = Depends(get_video_extractor)
):
    """
    Extract text from video URL and ingest into knowledge graph.
    """
    try:
        # 1. Validate request
        if not request.url or not request.url.strip():
            raise ValidationException("Video URL cannot be empty")
            
        logger.info(f"Starting video ingest: {request.url}")
        
        # 2. Extract text from video
        start_time = datetime.utcnow()
        try:
            extracted_text, metadata = await video_extractor.extract(request.url)
        except Exception as e:
            logger.error(f"Video extraction failed: {e}", exc_info=True)
            raise HTTPException(
                status_code=500,
                detail=f"Video extraction failed: {str(e)}"
            )
            
        if not extracted_text or not extracted_text.strip():
            raise ValidationException(
                "No text could be extracted from this video. "
                "Check if the URL is accessible and has audio/subtitles available."
            )
            
        # 3. Add metadata about source video
        content = extracted_text + f"\n\n---\nSource Video: {request.url}"
        
        # 4. Create ingest request
        ingest_request = IngestRequest(
            content=content,
            source=request.source,
            timestamp=datetime.utcnow(),
            session_id=request.session_id,
            user_id=request.user_id,
            metadata={
                "video_url": request.url,
                "video_metadata": metadata,
                "content_type": "video_transcript"
            }
        )
        
        # 5. Process ingest
        result = await ingest_service.ingest(ingest_request)
        
        # Add extraction info to message
        if result.status == ProcessingStatus.COMPLETED:
            result.message = f"{result.message} | Extracted {len(extracted_text)} characters from video"
            
        took_ms = int((datetime.utcnow() - start_time).total_seconds() * 1000)
        logger.info(f"✅ Video ingest completed in {took_ms}ms, {result.status}")
        
        return result
        
    except ValidationException:
        raise
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Video ingest failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Video ingest failed: {str(e)}")


@router.get(
    "/status",
    summary="Get video extractor service status",
)
async def get_video_extractor_status(
    video_extractor: VideoExtractor = Depends(get_video_extractor)
):
    """Check if video extractor service is ready"""
    return {
        "status": "ready" if video_extractor.is_available() else "not_ready",
        "whisper_available": video_extractor.use_whisper,
        "initialized": video_extractor._initialized
    }
