# modules/tts_engine.py - Text-to-Speech Engine Module
"""
Text-to-Speech Engine Module
============================

Converts translated news summaries into natural-sounding speech.
Supports multiple TTS engines including gTTS (Google Text-to-Speech) and Coqui TTS.

Features:
- Google Text-to-Speech (gTTS) integration
- Coqui TTS for offline speech synthesis
- Multiple language and voice support
- Audio format conversion (MP3, WAV)
- Speed and pitch adjustment
- Batch audio generation
"""

import logging
import asyncio
import os
import hashlib
from datetime import datetime
from typing import List, Dict, Optional, Tuple, Union
import threading

# Google Text-to-Speech (free)
try:
    from gtts import gTTS, lang
    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False

# Coqui TTS (offline)
try:
    from TTS.api import TTS
    import torch
    COQUI_AVAILABLE = True
except ImportError:
    COQUI_AVAILABLE = False

# Audio processing
try:
    from pydub import AudioSegment
    from pydub.effects import speedup
    PYDUB_AVAILABLE = True
except ImportError:
    PYDUB_AVAILABLE = False

logger = logging.getLogger(__name__)

class TTSEngine:
    """
    Text-to-Speech engine with multiple backend support
    """
    
    def __init__(self, config: Dict):
        """
        Initialize TTS engine with configuration
        
        Args:
            config: TTS configuration dictionary
        """
        self.config = config
        self.service = config.get('service', 'gtts')  # 'gtts' or 'coqui'
        self.output_format = config.get('output_format', 'mp3')
        self.output_dir = config.get('output_dir', 'output/audio')
        self.speed = config.get('speed', 1.0)
        self.language_voices = config.get('language_voices', {})
        
        # Supported languages for each service
        self.gtts_languages = self._get_gtts_languages()
        self.coqui_models = {}
        self.coqui_tts = None
        
        # Thread-safe operations
        self._generation_lock = threading.Lock()
        
        # Ensure output directory exists
        os.makedirs(self.output_dir, exist_ok=True)
        
        logger.info(f"Initialized TTSEngine with service: {self.service}")
        logger.info(f"Output format: {self.output_format}")
        logger.info(f"Output directory: {self.output_dir}")
        
        # Initialize TTS service
        asyncio.create_task(self._initialize_service())
    
    def _get_gtts_languages(self) -> Dict[str, str]:
        """Get supported languages for gTTS"""
        if GTTS_AVAILABLE:
            try:
                return lang.tts_langs()
            except Exception as e:
                logger.error(f"Failed to get gTTS languages: {e}")
        
        # Fallback language mapping
        return {
            'en': 'English',
            'hi': 'Hindi',
            'fr': 'French',
            'de': 'German',
            'es': 'Spanish',
            'zh': 'Chinese',
            'ja': 'Japanese',
            'ko': 'Korean',
            'ar': 'Arabic',
            'pt': 'Portuguese',
            'ru': 'Russian',
            'it': 'Italian'
        }
    
    async def _initialize_service(self):
        """Initialize the selected TTS service"""
        try:
            if self.service == 'gtts' and GTTS_AVAILABLE:
                logger.info("gTTS service initialized")
            elif self.service == 'coqui' and COQUI_AVAILABLE:
                await self._initialize_coqui()
            else:
                logger.error(f"TTS service '{self.service}' not available")
                # Fallback to available service
                if GTTS_AVAILABLE:
                    self.service = 'gtts'
                    logger.info("Falling back to gTTS")
                else:
                    logger.error("No TTS service available")
        except Exception as e:
            logger.error(f"Failed to initialize TTS service: {e}")
    
    async def _initialize_coqui(self):
        """Initialize Coqui TTS models"""
        try:
            logger.info("Initializing Coqui TTS...")
            
            # Initialize with a multilingual model
            model_name = "tts_models/multilingual/multi-dataset/your_tts"
            
            self.coqui_tts = TTS(model_name, progress_bar=False, gpu=torch.cuda.is_available())
            logger.info("Coqui TTS initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Coqui TTS: {e}")
            self.coqui_tts = None
    
    def _generate_filename(self, title: str, language: str, timestamp: str = None) -> str:
        """
        Generate unique filename for audio file
        
        Args:
            title: Article title
            language: Language code
            timestamp: Optional timestamp
            
        Returns:
            Generated filename
        """
        if timestamp is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Clean title for filename
        clean_title = "".join(c for c in title if c.isalnum() or c in (' ', '-', '_')).rstrip()
        clean_title = clean_title.replace(' ', '_')[:50]  # Limit length
        
        filename = f"{clean_title}_{language}_{timestamp}.{self.output_format}"
        return os.path.join(self.output_dir, filename)
    
    def _get_audio_hash(self, text: str, language: str) -> str:
        """Generate hash for audio caching"""
        content = f"{text}_{language}_{self.speed}_{self.service}"
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    
    async def synthesize_speech(self, text: str, language: str = 'en', title: str = "audio") -> Optional[str]:
        """
        Convert text to speech
        
        Args:
            text: Text to convert to speech
            language: Language code
            title: Title for filename generation
            
        Returns:
            Path to generated audio file or None if failed
        """
        try:
            # Check if language is supported
            if not self._is_language_supported(language):
                logger.warning(f"Language {language} not supported, using English")
                language = 'en'
            
            # Generate output filename
            output_file = self._generate_filename(title, language)
            
            # Check if file already exists
            if os.path.exists(output_file):
                logger.info(f"Audio file already exists: {output_file}")
                return output_file
            
            # Generate speech based on service
            success = False
            if self.service == 'gtts':
                success = await self._gtts_synthesize(text, language, output_file)
            elif self.service == 'coqui':
                success = await self._coqui_synthesize(text, language, output_file)
            
            if success:
                # Apply speed adjustment if needed
                if self.speed != 1.0 and PYDUB_AVAILABLE:
                    await self._adjust_audio_speed(output_file)
                
                logger.info(f"Successfully generated audio: {output_file}")
                return output_file
            else:
                logger.error(f"Failed to generate audio for language: {language}")
                return None
                
        except Exception as e:
            logger.error(f"Error in speech synthesis: {e}")
            return None
    
    async def _gtts_synthesize(self, text: str, language: str, output_file: str) -> bool:
        """
        Generate speech using Google Text-to-Speech
        
        Args:
            text: Text to synthesize
            language: Language code
            output_file: Output file path
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Run in thread to avoid blocking
            loop = asyncio.get_event_loop()
            
            def _generate():
                with self._generation_lock:
                    tts = gTTS(
                        text=text,
                        lang=language,
                        slow=False
                    )
                    tts.save(output_file)
                    return True
            
            success = await loop.run_in_executor(None, _generate)
            return success
            
        except Exception as e:
            logger.error(f"gTTS synthesis failed: {e}")
            return False
    
    async def _coqui_synthesize(self, text: str, language: str, output_file: str) -> bool:
        """
        Generate speech using Coqui TTS
        
        Args:
            text: Text to synthesize
            language: Language code
            output_file: Output file path
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if not self.coqui_tts:
                logger.error("Coqui TTS not initialized")
                return False
            
            # Run in thread to avoid blocking
            loop = asyncio.get_event_loop()
            
            def _generate():
                with self._generation_lock:
                    # Get language-specific voice if configured
                    speaker = self.language_voices.get(language)
                    
                    if speaker:
                        self.coqui_tts.tts_to_file(
                            text=text,
                            speaker=speaker,
                            file_path=output_file
                        )
                    else:
                        self.coqui_tts.tts_to_file(
                            text=text,
                            file_path=output_file
                        )
                    return True
            
            success = await loop.run_in_executor(None, _generate)
            return success
            
        except Exception as e:
            logger.error(f"Coqui TTS synthesis failed: {e}")
            return False
    
    async def _adjust_audio_speed(self, audio_file: str) -> bool:
        """
        Adjust audio playback speed
        
        Args:
            audio_file: Path to audio file
            
        Returns:
            True if successful
        """
        try:
            if not PYDUB_AVAILABLE:
                logger.warning("pydub not available for speed adjustment")
                return False
            
            # Load audio
            audio = AudioSegment.from_file(audio_file)
            
            # Adjust speed
            if self.speed > 1.0:
                audio = speedup(audio, playback_speed=self.speed)
            elif self.speed < 1.0:
                # Slow down audio
                audio = audio._spawn(audio.raw_data, overrides={
                    "frame_rate": int(audio.frame_rate * self.speed)
                }).set_frame_rate(audio.frame_rate)
            
            # Save adjusted audio
            audio.export(audio_file, format=self.output_format)
            return True
            
        except Exception as e:
            logger.error(f"Speed adjustment failed: {e}")
            return False
    
    def _is_language_supported(self, language: str) -> bool:
        """Check if language is supported by current TTS service"""
        if self.service == 'gtts':
            return language in self.gtts_languages
        elif self.service == 'coqui':
            return True  # Coqui TTS supports multiple languages
        return False
    
    async def generate_audio(self, title: str, summary: str, translations: Dict[str, str]) -> List[str]:
        """
        Generate audio files for summary and all translations
        
        Args:
            title: Article title
            summary: Original summary (English)
            translations: Dictionary of language code -> translated text
            
        Returns:
            List of generated audio file paths
        """
        audio_files = []
        
        logger.info(f"Generating audio for: {title[:50]}...")
        
        try:
            # Generate English audio first
            english_audio = await self.synthesize_speech(summary, 'en', title)
            if english_audio:
                audio_files.append(english_audio)
            
            # Generate audio for translations
            for lang_code, translated_text in translations.items():
                try:
                    audio_file = await self.synthesize_speech(translated_text, lang_code, title)
                    if audio_file:
                        audio_files.append(audio_file)
                        logger.info(f"Generated {lang_code} audio for: {title[:30]}...")
                    else:
                        logger.warning(f"Failed to generate {lang_code} audio")
                except Exception as e:
                    logger.error(f"Error generating {lang_code} audio: {e}")
                    continue
            
            logger.info(f"Generated {len(audio_files)} audio files for: {title[:30]}...")
            return audio_files
            
        except Exception as e:
            logger.error(f"Error in audio generation: {e}")
            return audio_files
    
    async def generate_batch_audio(self, articles: List[Dict]) -> List[List[str]]:
        """
        Generate audio files for multiple articles
        
        Args:
            articles: List of article dictionaries with translations
            
        Returns:
            List of audio file paths for each article
        """
        logger.info(f"Generating audio for {len(articles)} articles")
        
        results = []
        for i, article in enumerate(articles):
            try:
                audio_files = await self.generate_audio(
                    article['title'],
                    article['summary'],
                    article.get('translations', {})
                )
                results.append(audio_files)
                logger.info(f"Generated audio for article {i+1}/{len(articles)}")
            except Exception as e:
                logger.error(f"Failed to generate audio for article {i+1}: {e}")
                results.append([])
        
        return results
    
    def get_audio_info(self, audio_file: str) -> Dict:
        """
        Get information about an audio file
        
        Args:
            audio_file: Path to audio file
            
        Returns:
            Audio file information
        """
        info = {
            'file_path': audio_file,
            'exists': os.path.exists(audio_file),
            'size_bytes': 0,
            'duration_seconds': 0,
            'format': self.output_format
        }
        
        if info['exists']:
            try:
                info['size_bytes'] = os.path.getsize(audio_file)
                
                if PYDUB_AVAILABLE:
                    audio = AudioSegment.from_file(audio_file)
                    info['duration_seconds'] = len(audio) / 1000.0
                    info['channels'] = audio.channels
                    info['frame_rate'] = audio.frame_rate
                    info['sample_width'] = audio.sample_width
                
            except Exception as e:
                logger.error(f"Error getting audio info: {e}")
        
        return info
    
    def cleanup_old_files(self, max_age_hours: int = 24):
        """
        Clean up old audio files
        
        Args:
            max_age_hours: Maximum age of files to keep
        """
        try:
            import time
            current_time = time.time()
            cutoff_time = current_time - (max_age_hours * 3600)
            
            removed_count = 0
            for filename in os.listdir(self.output_dir):
                file_path = os.path.join(self.output_dir, filename)
                if os.path.isfile(file_path):
                    file_time = os.path.getmtime(file_path)
                    if file_time < cutoff_time:
                        os.remove(file_path)
                        removed_count += 1
            
            logger.info(f"Cleaned up {removed_count} old audio files")
            
        except Exception as e:
            logger.error(f"Error cleaning up audio files: {e}")
    
    def get_service_info(self) -> Dict:
        """
        Get information about the TTS service
        
        Returns:
            Service information dictionary
        """
        return {
            'service': self.service,
            'output_format': self.output_format,
            'output_dir': self.output_dir,
            'speed': self.speed,
            'gtts_available': GTTS_AVAILABLE,
            'coqui_available': COQUI_AVAILABLE,
            'pydub_available': PYDUB_AVAILABLE,
            'supported_languages': list(self.gtts_languages.keys()) if self.service == 'gtts' else ['multilingual'],
            'total_audio_files': len([f for f in os.listdir(self.output_dir) if f.endswith(('.mp3', '.wav'))])
        }

# Utility functions for testing
async def test_tts_engine():
    """Test the TTS engine with sample text"""
    config = {
        'service': 'gtts',
        'output_format': 'mp3',
        'output_dir': 'test_audio',
        'speed': 1.0
    }
    
    tts_engine = TTSEngine(config)
    
    # Wait for initialization
    await asyncio.sleep(1)
    
    # Test text
    sample_text = "This is a test of the text-to-speech system. It should generate clear and natural speech."
    
    print(f"Generating speech for: {sample_text}")
    
    # Test English
    audio_file = await tts_engine.synthesize_speech(sample_text, 'en', 'test_audio')
    if audio_file:
        print(f"Generated English audio: {audio_file}")
        audio_info = tts_engine.get_audio_info(audio_file)
        print(f"Audio info: {audio_info}")
    
    # Test with translations
    translations = {
        'fr': 'Ceci est un test du système de synthèse vocale.',
        'es': 'Esta es una prueba del sistema de texto a voz.',
        'de': 'Dies ist ein Test des Text-to-Speech-Systems.'
    }
    
    audio_files = await tts_engine.generate_audio('Test Article', sample_text, translations)
    print(f"Generated {len(audio_files)} audio files total")
    
    return audio_files

if __name__ == "__main__":
    # Test the TTS engine
    asyncio.run(test_tts_engine())