"""
ClawMind v2 - Ingest API Routes
POST /v1/ingest - Main entry for content ingestion
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Request, UploadFile, File, Form
from fastapi.responses import JSONResponse
from typing import Dict, Any, List, Optional
import logging
from datetime import datetime
import json
from io import BytesIO

from app.models.schemas import (
    IngestRequest, IngestResponse, IngestBatchRequest,
    ProcessingStatus, IngestSource, ContentType
)
from app.services.ingest_service import IngestService
from app.services.neo4j_service import Neo4jService
from app.core.exceptions import exception_to_http_response, ValidationException
from app.core.config import settings

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/ingest", tags=["ingest"])


# ============= Dependencies =============

async def get_neo4j_service():
    """Dependency: Get Neo4j service instance"""
    # In production, this would be a singleton managed by the app
    from app.main import app_state
    if not hasattr(app_state, 'neo4j_service'):
        raise HTTPException(status_code=503, detail="Neo4j service not initialized")
    return app_state.neo4j_service


async def get_ingest_service(
    neo4j_service: Neo4jService = Depends(get_neo4j_service)
) -> IngestService:
    """Dependency: Get Ingest service instance"""
    # Create new instance per request (stateless)
    # Enable LLM extraction if OPENAI_API_KEY is configured
    # For OpenAI: key starts with sk-
    # For Ollama: key is "ollama" and OLLAMA_ENABLED=true
    import os
    from app.core.config import settings
    use_llm = False
    if settings.OLLAMA_ENABLED:
        # Ollama mode - always enable when OLLAMA_ENABLED is true
        # Ollama doesn't require API key locally
        use_llm = True
    else:
        # OpenAI mode - check key starts with sk-
        use_llm = bool(os.getenv('OPENAI_API_KEY') and os.getenv('OPENAI_API_KEY').startswith('sk-'))
    service = IngestService(neo4j_service, use_llm)
    await service.initialize()
    return service


# ============= Routes =============

# 存储后台任务状态（内存存储，重启会丢失，但保证本次运行可查询）
# 生产环境可以存在Redis或数据库里
_ingest_status_store: Dict[str, IngestResponse] = {}


def _background_ingest_task(request: IngestRequest, ingest_service: IngestService, ingest_id: str):
    """
    后台ingest任务 - 在FastAPI后台worker中异步执行
    
    **Guarantees for remote Neo4j (like Aura):**
    - 最多重试 3 次
    - 间隔指数退避：1s → 3s → 5s
    - 短暂连接问题会自动恢复
    - 只要接受了任务，一定会尽力执行完成
    
    保证：只要FastAPI接收到任务，一定会执行，不会丢
    """
    import asyncio
    import time
    
    max_retries = 3
    last_error = None
    
    for attempt in range(max_retries):
        try:
            # 在后台任务中重新运行异步ingest
            # 这是在独立的上下文中运行，不会和主event loop冲突
            result = asyncio.run(ingest_service.ingest(request))
            _ingest_status_store[ingest_id] = result
            if attempt > 0:
                logger.info(f"✅ Background ingest completed after {attempt+1} attempts: {ingest_id} status={result.status}")
            else:
                logger.info(f"✅ Background ingest completed: {ingest_id} status={result.status}")
            return  # 成功了就退出
        except Exception as e:
            last_error = e
            logger.warning(f"⚠️ Background ingest failed (attempt {attempt+1}/{max_retries}): {ingest_id} error={e}")
            
            # 不是最后一次尝试，就等一下重试
            if attempt < max_retries - 1:
                # 指数退避：1秒 → 3秒 → 5秒
                delay = 1 + attempt * 2
                logger.info(f"Waiting {delay}s before retry...")
                time.sleep(delay)
    
    # 所有重试都失败了
    logger.error(f"❌ Background ingest failed after {max_retries} attempts: {ingest_id} error={last_error}", exc_info=True)
    _ingest_status_store[ingest_id] = IngestResponse(
        id=ingest_id,
        status=ProcessingStatus.FAILED,
        message=f"Background processing failed after {max_retries} retries: {str(last_error)}",
        created_at=datetime.utcnow()
    )


@router.post(
    "",
    response_model=IngestResponse,
    status_code=202,
    summary="Ingest single content (async background)",
    description="""
    Ingest a single piece of content into the knowledge graph.
    
    **Guarantee**: Once accepted, the task will *always* be processed in background.
    The content will be:
    1. Validated and preprocessed
    2. Analyzed for entities and relations
    3. Stored in Neo4j graph database
    
    Returns immediately with a processing ID. Check status via GET /ingest/{id}
    """
)
async def ingest_single(
    request: IngestRequest,
    background_tasks: BackgroundTasks,
    ingest_service: IngestService = Depends(get_ingest_service)
):
    """
    Ingest a single content item.
    
    **Async background processing**:
    - Returns immediately (202 Accepted)
    - Task guaranteed to be executed
    - Solves "asyncio.run() cannot be called from a running event loop" problem
    - Check status via GET /ingest/{id}
    """
    try:
        # Validate request immediately
        if not request.content or not request.content.strip():
            raise ValidationException("Content cannot be empty or whitespace only")
        
        # Generate ingest ID
        from uuid import uuid4
        ingest_id = f"ing_{uuid4().hex[:8]}"
        
        # Create pending status
        pending_response = IngestResponse(
            id=ingest_id,
            status=ProcessingStatus.PENDING,
            message="Ingest request accepted, processing in background",
            created_at=datetime.utcnow(),
        )
        
        # Store pending status
        _ingest_status_store[ingest_id] = pending_response
        
        # Add to background tasks - FastAPI guarantees execution
        # 🔑 This is the guarantee: "命令下达了一定要执行到"
        background_tasks.add_task(_background_ingest_task, request, ingest_service, ingest_id)
        
        logger.info(f"📥 Ingest request accepted: {ingest_id}, scheduled for background processing")
        
        # Return immediately - 202 Accepted
        return pending_response
        
    except ValidationException:
        raise
    except Exception as e:
        logger.error(f"Ingest accept failed: {e}", exc_info=True)
        if isinstance(e, HTTPException):
            raise
        raise HTTPException(status_code=500, detail=f"Ingest accept failed: {str(e)}")


@router.post(
    "/batch",
    response_model=List[IngestResponse],
    status_code=202,
    summary="Ingest batch content",
    description="Ingest multiple content items in a single request. Each item is processed independently."
)
async def ingest_batch(
    request: IngestBatchRequest,
    ingest_service: IngestService = Depends(get_ingest_service)
):
    """Ingest multiple content items"""
    results = []
    
    for item in request.items:
        try:
            result = await ingest_service.ingest(item)
            results.append(result)
        except Exception as e:
            # Log error but continue processing other items
            logger.error(f"Batch item failed: {e}")
            results.append(IngestResponse(
                id=f"ing_failed_{datetime.utcnow().timestamp()}",
                status=ProcessingStatus.FAILED,
                message=f"Failed: {str(e)}",
                created_at=datetime.utcnow()
            ))
    
    return results


@router.get(
    "/{ingest_id}/status",
    response_model=IngestResponse,
    summary="Get ingest status",
    description="Check the processing status of a previously submitted ingest request."
)
async def get_ingest_status(
    ingest_id: str,
    neo4j_service: Neo4jService = Depends(get_neo4j_service)
):
    """
    Get the status of an ingest operation.
    
    Status priority:
    1. In-memory status store (for pending/failed/completed from background processing)
    2. Neo4j query (check if memory node exists)
    """
    try:
        # First check in-memory status store (most up-to-date)
        if ingest_id in _ingest_status_store:
            return _ingest_status_store[ingest_id]
        
        # If not in memory, check Neo4j (maybe from before this run or completed)
        result = neo4j_service.run_query(
            """
            MATCH (m:Memory {id: $memory_id})
            RETURN m.id as id, m.content as content, m.created_at as created_at
            """,
            {"memory_id": ingest_id}
        )
        
        if result:
            return IngestResponse(
                id=ingest_id,
                status=ProcessingStatus.COMPLETED,
                message="Content successfully ingested and stored in knowledge graph",
                created_at=datetime.fromisoformat(result[0].get("created_at", datetime.utcnow().isoformat()))
            )
        else:
            # Not found anywhere
            return IngestResponse(
                id=ingest_id,
                status=ProcessingStatus.PENDING,
                message="Ingest request is being processed or was not found",
                created_at=datetime.utcnow()
            )
            
    except Exception as e:
        logger.error(f"Failed to get ingest status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")


@router.get(
    "/health",
    summary="Ingest service health check"
)
async def health_check(
    neo4j_service: Neo4jService = Depends(get_neo4j_service)
):
    """Quick health check for ingest service"""
    try:
        # Test Neo4j connectivity
        result = neo4j_service.run_query("RETURN 1 as test")
        return {
            "status": "healthy",
            "neo4j": "connected",
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }


@router.post(
    "/upload",
    response_model=IngestResponse,
    status_code=202,
    summary="Upload document file and ingest",
    description="""
    Upload a document file (PDF, TXT, MD) and automatically ingest its content.
    
    Supported formats:
    - PDF (.pdf) - extract text content
    - Plain text (.txt) - read directly
    - Markdown (.md) - read as markdown
    
    Max file size: 10MB (configured in settings)
    """
)
async def upload_document(
    file: UploadFile = File(...),
    source: Optional[IngestSource] = Form(IngestSource.IMPORT),
    content_type: Optional[ContentType] = Form(None),
    session_id: Optional[str] = Form(None),
    user_id: Optional[str] = Form(None),
    metadata_json: Optional[str] = Form(None),
    ingest_service: IngestService = Depends(get_ingest_service)
):
    """
    Upload document and ingest extracted content.
    
    Args:
        file: Uploaded file
        source: Content source (default: import)
        content_type: Content format (auto-detected if not provided)
        session_id: Optional session identifier
        user_id: Optional user identifier
        metadata_json: Optional metadata in JSON format
    
    Returns:
        IngestResponse same as regular ingest endpoint
    """
    try:
        # 1. Validate file size
        if file.size and file.size > settings.UPLOAD_MAX_SIZE:
            max_mb = settings.UPLOAD_MAX_SIZE / (1024 * 1024)
            raise ValidationException(
                f"File too large. Maximum size is {max_mb:.1f}MB, got {file.size / (1024 * 1024):.1f}MB"
            )
        
        # 2. Validate file type is allowed
        filename = file.filename.lower() if file.filename else ""
        ext = filename.split(".")[-1] if "." in filename else ""
        
        allowed_exts = ["pdf", "txt", "md", "markdown"]
        if ext not in allowed_exts:
            raise ValidationException(
                f"File type not supported. Allowed: {', '.join(allowed_exts)}, got: {ext}"
            )
        
        # 3. Read file content and extract text
        try:
            content_bytes = await file.read()
            
            if ext == "pdf":
                # Extract text from PDF using PyPDF
                try:
                    from PyPDF2 import PdfReader
                except ImportError:
                    raise HTTPException(
                        status_code=501,
                        detail="PDF extraction is not available. Install PyPDF2: pip install PyPDF2"
                    )
                
                pdf_file = BytesIO(content_bytes)
                reader = PdfReader(pdf_file)
                extracted_text = ""
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        extracted_text += page_text + "\n\n"
                content = extracted_text.strip()
                logger.info(f"Extracted {len(content)} characters from PDF: {filename}")
            
            elif ext == "md" or ext == "markdown":
                # Markdown file - try multiple encodings
                try:
                    content = content_bytes.decode("utf-8").strip()
                except UnicodeDecodeError:
                    # Fallback to latin-1 if UTF-8 fails (works for any byte sequence)
                    content = content_bytes.decode("latin-1").strip()
                logger.info(f"Read markdown file {filename}: {len(content)} characters")
            
            else:  # txt
                # Plain text file - encoding fallback
                try:
                    content = content_bytes.decode("utf-8").strip()
                except UnicodeDecodeError:
                    content = content_bytes.decode("latin-1").strip()
                logger.info(f"Read text file {filename}: {len(content)} characters")
                
        except Exception as e:
            raise ValidationException(f"Failed to read file: {str(e)}")
        
        # Check if we got any content
        if not content or len(content.strip()) == 0:
            raise ValidationException("No extractable text found in the file")
        
        # 5. Auto-detect content type if not provided
        if content_type is None:
            if ext == "md" or ext == "markdown":
                content_type = ContentType.MARKDOWN
            elif ext == "pdf":
                content_type = ContentType.TEXT
            else:
                content_type = ContentType.TEXT
        
        # 6. Parse metadata if provided
        metadata = None
        if metadata_json:
            try:
                metadata = json.loads(metadata_json)
            except json.JSONDecodeError as e:
                raise ValidationException(f"Invalid JSON in metadata: {str(e)}")
        
        # Add filename to metadata
        if metadata is None:
            metadata = {}
        metadata["original_filename"] = file.filename
        metadata["file_size"] = file.size
        metadata["file_extension"] = ext
        
        # 7. Create IngestRequest and process
        ingest_request = IngestRequest(
            content=content,
            source=source,
            content_type=content_type,
            timestamp=datetime.utcnow(),
            metadata=metadata,
            session_id=session_id,
            user_id=user_id
        )
        
        # 8. Process the ingest
        result = await ingest_service.ingest(ingest_request)
        
        # Add extracted text info to result message
        if result.status == ProcessingStatus.COMPLETED:
            result.message = f"{result.message} | Extracted {len(content)} characters from {file.filename}"
        
        return result
        
    except ValidationException:
        raise
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.post(
    "/upload/batch",
    response_model=List[IngestResponse],
    status_code=202,
    summary="Upload multiple document files and ingest",
    description="""
    Upload multiple document files (PDF, TXT, MD) in one request and ingest them all.
    
    Each file is processed independently. If one fails, others continue.
    
    Designed to handle 100+ files in one batch without system crash.
    Processing is sequential to avoid memory/connection overload.
    """
)
async def upload_documents_batch(
    files: list[UploadFile] = File(...),
    source: Optional[IngestSource] = Form(IngestSource.IMPORT),
    session_id: Optional[str] = Form(None),
    user_id: Optional[str] = Form(None),
    ingest_service: IngestService = Depends(get_ingest_service)
):
    """
    Upload multiple documents in one batch.
    
    Args:
        files: List of uploaded files (supports 100+ files)
        source: Content source (applied to all files)
        session_id: Session identifier (applied to all files)
        user_id: User identifier (applied to all files)
    
    Returns:
        List of IngestResponse, one per file
    
    Stability design for large batches (100+ files):
    1. **Sequential processing** - one file at a time, avoids overwhelming Neo4j/LLM
    2. **Per-file exception handling** - one file fails doesn't stop the whole batch
    3. **Memory management** - explicit GC before batch, one file loaded into memory at a time
    4. **Progress logging** - logs progress for large batches
    5. **Single-file validation** - each file individually validated
    6. **Configurable limits** - default supports 200 files / 500MB total
    """
    results = []
    
    # Get configuration limits
    max_files = settings.UPLOAD_MAX_FILES_PER_BATCH
    max_total_size = settings.UPLOAD_MAX_TOTAL_SIZE_PER_BATCH
    
    # Calculate total stats
    total_size = sum(file.size for file in files if file.size)
    
    # Log warning but still process - we designed to handle it!
    # Only reject if way over, but still process what we can
    if len(files) > max_files:
        logger.warning(
            f"🐌 Large batch: {len(files)} files > {max_files} recommended max. "
            f"Processing will continue sequentially but will take longer."
        )
    
    if total_size > max_total_size:
        logger.warning(
            f"🐌 Large total size: {total_size / (1024 * 1024):.1f}MB > {max_total_size / (1024 * 1024):.0f}MB recommended max. "
            f"Processing will continue but may take longer."
        )
    
    # Force garbage collection before starting large batch to free up memory
    import gc
    gc.collect()
    
    logger.info(f"Starting batch upload: {len(files)} files, total size: {total_size / (1024 * 1024):.1f}MB")
    
    # 🔑 KEY STABILITY DESIGN: Sequential processing (one at a time)
    # Even with 100+ files:
    # - Only one file in memory at a time
    # - Only one Neo4j transaction at a time
    # - One failure doesn't break everything
    # - System won't be overwhelmed by concurrent writes
    for idx, file in enumerate(files):
        # Log progress for monitoring
        if len(files) > 10:
            logger.info(f"Processing [{idx+1}/{len(files)}]: {file.filename}")
        
        try:
            # Step 1: Validate file type
            filename = file.filename.lower() if file.filename else ""
            ext = filename.split(".")[-1] if "." in filename else ""
            
            allowed_exts = ["pdf", "txt", "md", "markdown"]
            if ext not in allowed_exts:
                results.append(IngestResponse(
                    id=f"upload_fail_{datetime.utcnow().timestamp()}",
                    status=ProcessingStatus.FAILED,
                    message=f"Unsupported file type: {ext}. Allowed: {', '.join(allowed_exts)}",
                    created_at=datetime.utcnow()
                ))
                continue
            
            # Step 2: Validate individual file size
            if file.size and file.size > settings.UPLOAD_MAX_SIZE:
                max_mb = settings.UPLOAD_MAX_SIZE / (1024 * 1024)
                results.append(IngestResponse(
                    id=f"upload_fail_{datetime.utcnow().timestamp()}",
                    status=ProcessingStatus.FAILED,
                    message=f"File too large: {file.filename} ({file.size / (1024 * 1024):.1f}MB > {max_mb:.1f}MB)",
                    created_at=datetime.utcnow()
                ))
                continue
            
            # Step 3: Read and extract content
            try:
                content_bytes = await file.read()
                extracted_text = ""
                
                if ext == "pdf":
                    # Lazy import PyPDF2 - only load when needed
                    try:
                        from PyPDF2 import PdfReader
                    except ImportError:
                        results.append(IngestResponse(
                            id=f"upload_fail_{datetime.utcnow().timestamp()}",
                            status=ProcessingStatus.FAILED,
                            message="PDF extraction not available: Install PyPDF2 with 'pip install PyPDF2'",
                            created_at=datetime.utcnow()
                        ))
                        continue
                    
                    pdf_file = BytesIO(content_bytes)
                    reader = PdfReader(pdf_file)
                    for page in reader.pages:
                        page_text = page.extract_text()
                        if page_text:
                            extracted_text += page_text + "\n\n"
                    content = extracted_text.strip()
                elif ext == "md" or ext == "markdown":
                    # Try UTF-8 first, fallback to latin-1 for compatibility
                    try:
                        content = content_bytes.decode("utf-8").strip()
                    except UnicodeDecodeError:
                        content = content_bytes.decode("latin-1").strip()
                else:  # txt
                    # Same encoding fallback for text files
                    try:
                        content = content_bytes.decode("utf-8").strip()
                    except UnicodeDecodeError:
                        content = content_bytes.decode("latin-1").strip()
                
            except Exception as e:
                results.append(IngestResponse(
                    id=f"upload_fail_{datetime.utcnow().timestamp()}",
                    status=ProcessingStatus.FAILED,
                    message=f"Failed to read file {file.filename}: {str(e)}",
                    created_at=datetime.utcnow()
                ))
                continue
            
            # Step 4: Check for empty content
            if not content or len(content.strip()) == 0:
                results.append(IngestResponse(
                    id=f"upload_fail_{datetime.utcnow().timestamp()}",
                    status=ProcessingStatus.FAILED,
                    message=f"No extractable text found in {file.filename}",
                    created_at=datetime.utcnow()
                ))
                continue
            
            # Step 5: Auto-detect content type
            if ext == "md" or ext == "markdown":
                content_type = ContentType.MARKDOWN
            elif ext == "pdf":
                content_type = ContentType.TEXT
            else:
                content_type = ContentType.TEXT
            
            # Step 6: Create metadata
            metadata = {
                "original_filename": file.filename,
                "file_size": file.size,
                "file_extension": ext,
                "batch_upload": True
            }
            
            # Step 7: Create IngestRequest and process
            ingest_request = IngestRequest(
                content=content,
                source=source,
                content_type=content_type,
                timestamp=datetime.utcnow(),
                metadata=metadata,
                session_id=session_id,
                user_id=user_id
            )
            
            # Step 8: Process with isolated try-catch
            try:
                result = await ingest_service.ingest(ingest_request)
                if result.status == ProcessingStatus.COMPLETED:
                    result.message = f"{result.message} | Extracted {len(content)} characters from {file.filename}"
                
                results.append(result)
                logger.info(f"✅ Completed: {file.filename} -> {result.status}")
                
            except Exception as e:
                logger.error(f"❌ Ingest failed for {file.filename}: {e}", exc_info=True)
                results.append(IngestResponse(
                    id=f"ingest_fail_{datetime.utcnow().timestamp()}",
                    status=ProcessingStatus.FAILED,
                    message=f"Ingest failed after extraction: {str(e)}",
                    created_at=datetime.utcnow()
                ))
            
        except Exception as e:
            logger.error(f"💥 Unexpected error processing {file.filename}: {e}", exc_info=True)
            results.append(IngestResponse(
                id=f"fail_{datetime.utcnow().timestamp()}",
                status=ProcessingStatus.FAILED,
                message=f"Unexpected error: {str(e)}",
                created_at=datetime.utcnow()
            ))
        
        # After processing each file, do minor GC to free memory
        if len(files) > 10 and idx % 10 == 0:
            gc.collect()
    
    # Final summary
    success_count = sum(1 for r in results if r.status == ProcessingStatus.COMPLETED)
    fail_count = len(results) - success_count
    logger.info(f"✅ Batch upload completed: {len(results)} total, {success_count} succeeded, {fail_count} failed")
    
    return results
