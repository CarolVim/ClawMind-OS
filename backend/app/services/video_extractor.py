"""
ClawMind v2 - Video Content Extractor Service
Extracts subtitle/audio from video URLs and converts to text for ingestion.

Supported:
- YouTube videos (via yt-dlp)
- Direct MP4/WebM URLs
- Any publicly accessible video URL

Dependencies:
- yt-dlp: for downloading audio from video URLs
- openai-whisper: for speech-to-text (local model)
- ffmpeg: for audio processing
"""
import logging
import os
import tempfile
from typing import Optional, Dict, Any, Tuple
from datetime import datetime

from app.core.config import settings

logger = logging.getLogger(__name__)


class VideoExtractor:
    """
    Extract text content from video URLs.
    Flow:
    1. Download audio track from video URL using yt-dlp
    2. Convert speech to text using OpenAI Whisper
    3. Return cleaned text ready for ingestion
    """
    
    def __init__(self):
        self._initialized = False
        self.whisper_model = None
        self.use_whisper = False
        
    def initialize(self):
        """Initialize the video extractor"""
        if self._initialized:
            return
            
        # Check if yt-dlp is available
        if not self._check_yt_dlp():
            logger.warning("❌ yt-dlp not found. Please install: pip install yt-dlp")
            self._initialized = False
            return False
            
        # Check if ffmpeg is available
        if not self._check_ffmpeg():
            logger.warning("❌ ffmpeg not found. Please install ffmpeg first")
            self._initialized = False
            return False
            
        # Try to initialize Whisper if available
        try:
            import whisper
            # Load small model for faster processing
            self.whisper_model = whisper.load_model("small")
            self.use_whisper = True
            logger.info("✅ Whisper speech-to-text initialized (small model)")
        except ImportError:
            logger.warning("⚠️ openai-whisper not installed. Subtitle extraction only.")
            self.use_whisper = False
        except Exception as e:
            logger.warning(f"⚠️ Failed to load Whisper: {e}. Subtitle extraction only.")
            self.use_whisper = False
            
        self._initialized = True
        logger.info("✅ VideoExtractor initialized")
        return True
        
    def _check_yt_dlp(self) -> bool:
        """Check if yt-dlp is available"""
        try:
            import yt_dlp
            return True
        except ImportError:
            return False
            
    def _check_ffmpeg(self) -> bool:
        """Check if ffmpeg is available on system"""
        import subprocess
        try:
            result = subprocess.run(['ffmpeg', '-version'], capture_output=True, text=True)
            return result.returncode == 0
        except FileNotFoundError:
            return False
            
    async def extract(self, video_url: str) -> Tuple[str, Dict[str, Any]]:
        """
        Extract text content from a video URL.
        
        Returns:
            (extracted_text, metadata)
        """
        if not self._initialized:
            raise RuntimeError("VideoExtractor not initialized")
            
        logger.info(f"Starting extraction from: {video_url}")
        
        # Create temp directory for this extraction
        with tempfile.TemporaryDirectory() as tmpdir:
            # Step 1: Download audio using yt-dlp
            audio_path = os.path.join(tmpdir, "audio.%(ext)s")
            
            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': audio_path,
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
                'quiet': True,
                'no_warnings': True,
            }
            
            try:
                import yt_dlp
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(video_url, download=True)
                    # Get the actual downloaded file path
                    downloaded_path = ydl.prepare_filename(info)
                    audio_file = downloaded_path.rsplit('.', 1)[0] + '.mp3'
                    
                    # Get metadata
                    metadata = {
                        'title': info.get('title', ''),
                        'description': info.get('description', ''),
                        'author': info.get('uploader', ''),
                        'duration': info.get('duration', 0),
                        'video_url': video_url,
                        'extracted_at': datetime.utcnow().isoformat(),
                    }
                    
                    logger.info(f"✅ Downloaded audio: {metadata['title']}")
                    
            except Exception as e:
                logger.error(f"❌ Failed to download video: {e}")
                raise RuntimeError(f"Failed to download video: {str(e)}")
                
            # Step 2: Try to get embedded subtitles first
            subtitles_text = self._extract_subtitles(info)
            
            # Step 3: If no subtitles and Whisper is available, do speech-to-text
            if not subtitles_text and self.use_whisper and self.whisper_model:
                logger.info("No subtitles found, using Whisper speech-to-text...")
                text = self._transcribe_audio(audio_file)
            elif subtitles_text:
                logger.info(f"✅ Using extracted subtitles ({len(subtitles_text)} characters)")
                text = subtitles_text
            else:
                text = ""
                logger.warning("⚠️ No subtitles available and Whisper not ready")
                
            # Combine title + description + extracted text
            full_text = self._combine_text(metadata, text)
            return full_text, metadata
            
    def _extract_subtitles(self, info: Dict) -> str:
        """Extract subtitles from video info if available"""
        subtitles = info.get('subtitles', {})
        if not subtitles:
            return ""
            
        # Prefer English, then any available
        preferred_langs = ['en', 'zh-CN', 'zh', 'zh-Hans']
        
        for lang in preferred_langs:
            if lang in subtitles:
                # Get first subtitle track
                track = subtitles[lang][0]
                # yt-dlp can give us the url, we'd need to download and parse
                # For now, just note that subtitles exist but require extra processing
                # TODO: actually download and parse VTT/SRT
                logger.info(f"Found {lang} subtitles, but parsing not implemented yet")
                break
                
        return ""
        
    def _transcribe_audio(self, audio_path: str) -> str:
        """Transcribe audio file to text using Whisper"""
        if not self.whisper_model:
            return ""
            
        result = self.whisper_model.transcribe(audio_path)
        text = result.get('text', '').strip()
        logger.info(f"✅ Whisper transcribed {len(text)} characters")
        return text
        
    def _combine_text(self, metadata: Dict, transcribed_text: str) -> str:
        """Combine all text content into final output"""
        parts = []
        
        if metadata.get('title'):
            parts.append(f"# {metadata['title']}")
            
        if metadata.get('author'):
            parts.append(f"Author: {metadata['author']}")
            
        if metadata.get('description'):
            parts.append("\n## Description\n" + metadata['description'])
            
        if transcribed_text:
            parts.append("\n## Transcript\n" + transcribed_text)
            
        return "\n".join(parts)
        
    def is_available(self) -> bool:
        """Check if the service is ready to use"""
        return self._initialized
