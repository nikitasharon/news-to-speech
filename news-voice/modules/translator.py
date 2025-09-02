# modules/translator.py - Multilingual Translation Module
"""
News Translator Module
======================

Handles translation of news summaries into multiple languages.
Supports both Google Translate API (free tier) and offline MarianMT models.

Features:
- Google Translate integration (free tier)
- MarianMT offline translation models
- Batch translation support
- Language detection and validation
- Translation caching
"""

import logging
import asyncio
from typing import List, Dict, Optional, Union, Tuple
import hashlib
import json
import os
from functools import lru_cache
import threading

# Google Translate (free version)
try:
    from googletrans import Translator as GoogleTranslator, LANGUAGES
    GOOGLE_AVAILABLE = True
except ImportError:
    GOOGLE_AVAILABLE = False
    logger.warning("googletrans not available. Install with: pip install googletrans==4.0.0rc1")

# Hugging Face MarianMT models (offline)
try:
    from transformers import MarianMTModel, MarianTokenizer, pipeline
    import torch
    MARIAN_AVAILABLE = True
except ImportError:
    MARIAN_AVAILABLE = False
    logger.warning("transformers not available for MarianMT models")

logger = logging.getLogger(__name__)

class NewsTranslator:
    """
    Multilingual news translator supporting multiple translation backends
    """
    
    def __init__(self, config: Dict):
        """
        Initialize translator with configuration
        
        Args:
            config: Translation configuration dictionary
        """
        self.config = config
        self.target_languages = config.get('target_languages', ['hi', 'fr', 'de', 'es'])
        self.service = config.get('service', 'googletrans')  # 'googletrans' or 'marian'
        self.cache_dir = config.get('cache_dir', 'cache/translations')
        
        # Initialize translation service
        self.google_translator = None
        self.marian_models = {}
        self._translation_cache = {}
        self._cache_lock = threading.Lock()
        
        # Ensure cache directory exists
        os.makedirs(self.cache_dir, exist_ok=True)
        
        # Language code mapping
        self.language_names = {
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
        
        logger.info(f"Initialized NewsTranslator with service: {self.service}")
        logger.info(f"Target languages: {self.target_languages}")
        
        # Initialize translation service
        asyncio.create_task(self._initialize_service())
    
    async def _initialize_service(self):
        """Initialize the selected translation service"""
        try:
            if self.service == 'googletrans' and GOOGLE_AVAILABLE:
                await self._initialize_google_translator()
            elif self.service == 'marian' and MARIAN_AVAILABLE:
                await self._initialize_marian_models()
            else:
                logger.error(f"Translation service '{self.service}' not available")
                # Fallback to available service
                if GOOGLE_AVAILABLE:
                    self.service = 'googletrans'
                    await self._initialize_google_translator()
                elif MARIAN_AVAILABLE:
                    self.service = 'marian'
                    await self._initialize_marian_models()
                else:
                    logger.error("No translation service available")
        except Exception as e:
            logger.error(f"Failed to initialize translation service: {e}")
    
    async def _initialize_google_translator(self):
        """Initialize Google Translator"""
        try:
            self.google_translator = GoogleTranslator()
            logger.info("Google Translator initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize Google Translator: {e}")
    
    async def _initialize_marian_models(self):
        """Initialize MarianMT models for offline translation"""
        try:
            logger.info("Loading MarianMT models...")
            
            # Define available model pairs
            model_mappings = {
                'en-hi': 'Helsinki-NLP/opus-mt-en-hi',
                'en-fr': 'Helsinki-NLP/opus-mt-en-fr',
                'en-de': 'Helsinki-NLP/opus-mt-en-de',
                'en-es': 'Helsinki-NLP/opus-mt-en-es',
                'en-zh': 'Helsinki-NLP/opus-mt-en-zh',
                'en-ru': 'Helsinki-NLP/opus-mt-en-ru'
            }
            
            # Load models for target languages
            for lang_code in self.target_languages:
                model_key = f'en-{lang_code}'
                if model_key in model_mappings:
                    try:
                        model_name = model_mappings[model_key]
                        logger.info(f"Loading model for {lang_code}: {model_name}")
                        
                        tokenizer = MarianTokenizer.from_pretrained(model_name)
                        model = MarianMTModel.from_pretrained(model_name)
                        
                        self.marian_models[lang_code] = {
                            'tokenizer': tokenizer,
                            'model': model,
                            'pipeline': pipeline(
                                "translation",
                                model=model,
                                tokenizer=tokenizer,
                                device=-1  # CPU
                            )
                        }
                        
                        logger.info(f"Successfully loaded model for {lang_code}")
                        
                    except Exception as e:
                        logger.error(f"Failed to load model for {lang_code}: {e}")
                else:
                    logger.warning(f"No MarianMT model available for language: {lang_code}")
            
            logger.info(f"Loaded MarianMT models for {len(self.marian_models)} languages")
            
        except Exception as e:
            logger.error(f"Failed to initialize MarianMT models: {e}")
    
    def _get_cache_key(self, text: str, target_lang: str) -> str:
        """Generate cache key for translation"""
        content = f"{text}_{target_lang}"
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    
    def _get_cached_translation(self, cache_key: str) -> Optional[str]:
        """Get translation from cache"""
        with self._cache_lock:
            return self._translation_cache.get(cache_key)
    
    def _cache_translation(self, cache_key: str, translation: str):
        """Cache translation"""
        with self._cache_lock:
            self._translation_cache[cache_key] = translation
    
    async def translate_text(self, text: str, target_lang: str, source_lang: str = 'en') -> Optional[str]:
        """
        Translate text to target language
        
        Args:
            text: Text to translate
            target_lang: Target language code
            source_lang: Source language code
            
        Returns:
            Translated text or None if translation fails
        """
        try:
            # Check cache first
            cache_key = self._get_cache_key(text, target_lang)
            cached_result = self._get_cached_translation(cache_key)
            if cached_result:
                return cached_result
            
            # Skip if target language is same as source
            if target_lang == source_lang:
                return text
            
            # Perform translation based on service
            translation = None
            if self.service == 'googletrans' and self.google_translator:
                translation = await self._google_translate(text, target_lang, source_lang)
            elif self.service == 'marian' and target_lang in self.marian_models:
                translation = await self._marian_translate(text, target_lang)
            
            if translation:
                self._cache_translation(cache_key, translation)
                return translation
            else:
                logger.warning(f"Translation failed for language: {target_lang}")
                return None
                
        except Exception as e:
            logger.error(f"Error translating to {target_lang}: {e}")
            return None
    
    async def _google_translate(self, text: str, target_lang: str, source_lang: str) -> Optional[str]:
        """
        Translate using Google Translate
        
        Args:
            text: Text to translate
            target_lang: Target language code
            source_lang: Source language code
            
        Returns:
            Translated text
        """
        try:
            # Run in thread to avoid blocking
            loop = asyncio.get_event_loop()
            
            def _translate():
                result = self.google_translator.translate(
                    text, 
                    src=source_lang, 
                    dest=target_lang
                )
                return result.text
            
            translation = await loop.run_in_executor(None, _translate)
            return translation
            
        except Exception as e:
            logger.error(f"Google Translate error: {e}")
            return None
    
    async def _marian_translate(self, text: str, target_lang: str) -> Optional[str]:
        """
        Translate using MarianMT models
        
        Args:
            text: Text to translate
            target_lang: Target language code
            
        Returns:
            Translated text
        """
        try:
            if target_lang not in self.marian_models:
                logger.warning(f"MarianMT model not available for: {target_lang}")
                return None
            
            model_info = self.marian_models[target_lang]
            
            # Run in thread to avoid blocking
            loop = asyncio.get_event_loop()
            
            def _translate():
                # Split long text into chunks
                max_length = 500  # MarianMT has token limits
                chunks = [text[i:i+max_length] for i in range(0, len(text), max_length)]
                
                translated_chunks = []
                for chunk in chunks:
                    if chunk.strip():
                        result = model_info['pipeline'](chunk)
                        if result and len(result) > 0:
                            translated_chunks.append(result[0]['translation_text'])
                        else:
                            translated_chunks.append(chunk)  # Fallback
                
                return ' '.join(translated_chunks)
            
            translation = await loop.run_in_executor(None, _translate)
            return translation
            
        except Exception as e:
            logger.error(f"MarianMT translation error for {target_lang}: {e}")
            return None
    
    async def translate_summary(self, summary: str, target_languages: Optional[List[str]] = None) -> Dict[str, str]:
        """
        Translate a summary into multiple languages
        
        Args:
            summary: Summary text to translate
            target_languages: List of target language codes (optional)
            
        Returns:
            Dictionary mapping language codes to translations
        """
        if target_languages is None:
            target_languages = self.target_languages
        
        translations = {}
        
        logger.info(f"Translating summary to {len(target_languages)} languages")
        
        # Create translation tasks
        tasks = []
        for lang_code in target_languages:
            task = self.translate_text(summary, lang_code)
            tasks.append((lang_code, task))
        
        # Execute translations concurrently
        for lang_code, task in tasks:
            try:
                translation = await task
                if translation:
                    translations[lang_code] = translation
                    lang_name = self.language_names.get(lang_code, lang_code)
                    logger.info(f"Successfully translated to {lang_name} ({lang_code})")
                else:
                    logger.warning(f"Failed to translate to {lang_code}")
            except Exception as e:
                logger.error(f"Error translating to {lang_code}: {e}")
        
        return translations
    
    async def translate_batch(self, summaries: List[str], target_languages: Optional[List[str]] = None) -> List[Dict[str, str]]:
        """
        Translate multiple summaries in batch
        
        Args:
            summaries: List of summaries to translate
            target_languages: Target language codes
            
        Returns:
            List of translation dictionaries
        """
        logger.info(f"Batch translating {len(summaries)} summaries")
        
        results = []
        for i, summary in enumerate(summaries):
            try:
                translations = await self.translate_summary(summary, target_languages)
                results.append(translations)
                logger.info(f"Translated summary {i+1}/{len(summaries)}")
            except Exception as e:
                logger.error(f"Failed to translate summary {i+1}: {e}")
                results.append({})
        
        return results
    
    def detect_language(self, text: str) -> Optional[Tuple[str, float]]:
        """
        Detect the language of input text
        
        Args:
            text: Text to analyze
            
        Returns:
            Tuple of (language_code, confidence) or None
        """
        if self.google_translator and GOOGLE_AVAILABLE:
            try:
                detection = self.google_translator.detect(text)
                return (detection.lang, detection.confidence)
            except Exception as e:
                logger.error(f"Language detection failed: {e}")
        
        return None
    
    def get_supported_languages(self) -> Dict[str, str]:
        """
        Get supported languages for current translation service
        
        Returns:
            Dictionary mapping language codes to language names
        """
        if self.service == 'googletrans' and GOOGLE_AVAILABLE:
            return LANGUAGES
        elif self.service == 'marian':
            return {code: self.language_names.get(code, code) 
                   for code in self.marian_models.keys()}
        else:
            return self.language_names
    
    def get_service_info(self) -> Dict:
        """
        Get information about the translation service
        
        Returns:
            Service information dictionary
        """
        return {
            'service': self.service,
            'target_languages': self.target_languages,
            'google_available': GOOGLE_AVAILABLE,
            'marian_available': MARIAN_AVAILABLE,
            'loaded_models': list(self.marian_models.keys()) if self.service == 'marian' else [],
            'cache_size': len(self._translation_cache)
        }

# Utility functions for testing
async def test_translator():
    """Test the translator with sample text"""
    config = {
        'target_languages': ['hi', 'fr', 'de'],
        'service': 'googletrans'  # or 'marian'
    }
    
    translator = NewsTranslator(config)
    
    # Wait for initialization
    await asyncio.sleep(2)
    
    sample_text = "Artificial intelligence is transforming the world of technology and business."
    
    print(f"Original text: {sample_text}")
    print(f"Translating to: {config['target_languages']}")
    
    translations = await translator.translate_summary(sample_text)
    
    for lang_code, translation in translations.items():
        lang_name = translator.language_names.get(lang_code, lang_code)
        print(f"{lang_name} ({lang_code}): {translation}")
    
    return translations

if __name__ == "__main__":
    # Test the translator
    asyncio.run(test_translator())