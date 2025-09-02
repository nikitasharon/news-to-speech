# main.py - Voice-Based Multilingual News Summarization and Delivery
"""
Voice-Based Multilingual News Summarization and Delivery System
================================================================

This system automatically:
1. Scrapes news articles from RSS feeds
2. Summarizes them using AI
3. Translates summaries to multiple languages
4. Converts to speech using TTS
5. Serves via a web interface

Author: Assistant
Date: 2025
"""

import os
import json
import logging
from datetime import datetime
from typing import List, Dict, Optional
import asyncio
from concurrent.futures import ThreadPoolExecutor

from modules.newsscraper import NewsScraper
from modules.summarizer import NewsSummarizer
from modules.translator import NewsTranslator
from modules.ttsengine import TTSEngine
from modules.webserver import NewsWebServer
from modules.database import DatabaseManager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/news_system.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class VoiceNewsSystem:
    """
    Main orchestrator for the Voice-Based Multilingual News System
    """
    
    def __init__(self, config_path: str = "config/config.json"):
        """Initialize the system with configuration"""
        self.config = self._load_config(config_path)
        self.setup_directories()
        
        # Initialize components
        self.scraper = NewsScraper(self.config['rss_feeds'])
        self.summarizer = NewsSummarizer(self.config['summarization'])
        self.translator = NewsTranslator(self.config['translation'])
        self.tts_engine = TTSEngine(self.config['tts'])
        self.web_server = NewsWebServer(self.config['web'])
        
        # Initialize database if enabled
        if self.config.get('database', {}).get('enabled', False):
            self.db = DatabaseManager(self.config['database'])
        else:
            self.db = None
            
        self.executor = ThreadPoolExecutor(max_workers=4)
        
    def _load_config(self, config_path: str) -> Dict:
        """Load configuration from JSON file"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.error(f"Configuration file not found: {config_path}")
            return self._get_default_config()
    
    def _get_default_config(self) -> Dict:
        """Return default configuration"""
        return {
            "rss_feeds": [
                "http://feeds.bbci.co.uk/news/world/rss.xml",
                "http://rss.cnn.com/rss/edition.rss",
                "https://feeds.npr.org/1001/rss.xml"
            ],
            "summarization": {
                "max_length": 150,
                "min_length": 50,
                "model_name": "facebook/bart-large-cnn"
            },
            "translation": {
                "target_languages": ["hi", "fr", "de", "es"],
                "service": "googletrans"  # or "marian"
            },
            "tts": {
                "service": "gtts",
                "output_format": "mp3",
                "speed": 1.0
            },
            "web": {
                "host": "127.0.0.1",
                "port": 5000,
                "debug": True
            },
            "database": {
                "enabled": False,
                "connection_string": "postgresql://localhost/voice_news"
            },
            "output": {
                "audio_directory": "output/audio",
                "summaries_directory": "output/summaries"
            }
        }
    
    def setup_directories(self):
        """Create necessary directories"""
        directories = [
            "logs",
            "output/audio",
            "output/summaries",
            "config",
            "static/css",
            "static/js",
            "templates"
        ]
        
        for directory in directories:
            os.makedirs(directory, exist_ok=True)
    
    async def process_news_cycle(self) -> Dict[str, List]:
        """
        Complete news processing cycle:
        1. Scrape articles
        2. Summarize
        3. Translate
        4. Convert to speech
        """
        logger.info("Starting news processing cycle...")
        
        try:
            # Step 1: Scrape news articles
            logger.info("Scraping news articles...")
            articles = await self.scraper.scrape_all_feeds()
            logger.info(f"Scraped {len(articles)} articles")

            articles = articles[:5]
            
            if not articles:
                logger.warning("No articles found")
                return {"articles": [], "audio_files": []}
            
            # Step 2: Summarize articles
            logger.info("Summarizing articles...")
            summarized_articles = []
            
            for article in articles:
                try:
                    summary = await self.summarizer.summarize(article['content'])
                    article['summary'] = summary
                    summarized_articles.append(article)
                    logger.info(f"Summarized: {article['title'][:50]}...")
                except Exception as e:
                    logger.error(f"Failed to summarize article '{article['title']}': {e}")
                    continue
            
            # Step 3: Translate summaries
            logger.info("Translating summaries...")
            translated_articles = []
            
            for article in summarized_articles:
                try:
                    translations = await self.translator.translate_summary(
                        article['summary'],
                        self.config['translation']['target_languages']
                    )
                    article['translations'] = translations
                    translated_articles.append(article)
                    logger.info(f"Translated: {article['title'][:50]}...")
                except Exception as e:
                    logger.error(f"Failed to translate article '{article['title']}': {e}")
                    continue
            
            # Step 4: Convert to speech
            logger.info("Converting to speech...")
            audio_files = []
            
            for article in translated_articles:
                try:
                    audio_paths = await self.tts_engine.generate_audio(
                        article['title'],
                        article['summary'],
                        article['translations']
                    )
                    article['audio_files'] = audio_paths
                    audio_files.extend(audio_paths)
                    logger.info(f"Generated audio for: {article['title'][:50]}...")
                except Exception as e:
                    logger.error(f"Failed to generate audio for '{article['title']}': {e}")
                    continue
            
            # Step 5: Save to database (if enabled)
            if self.db:
                try:
                    await self.db.save_articles(translated_articles)
                    logger.info("Saved articles to database")
                except Exception as e:
                    logger.error(f"Failed to save to database: {e}")
            
            # Step 6: Save summaries to files
            self._save_summaries(translated_articles)
            
            logger.info(f"News processing cycle completed. Generated {len(audio_files)} audio files.")
            
            return {
                "articles": translated_articles,
                "audio_files": audio_files
            }
            
        except Exception as e:
            logger.error(f"Error in news processing cycle: {e}")
            raise
    
    def _save_summaries(self, articles: List[Dict]):
        """Save text summaries to files"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        summary_file = f"output/summaries/summaries_{timestamp}.json"
        
        try:
            with open(summary_file, 'w', encoding='utf-8') as f:
                json.dump(articles, f, ensure_ascii=False, indent=2)
            logger.info(f"Saved summaries to {summary_file}")
        except Exception as e:
            logger.error(f"Failed to save summaries: {e}")
    
    async def run_scheduled(self, interval_minutes: int = 60):
        """Run the system on a schedule"""
        logger.info(f"Starting scheduled runs every {interval_minutes} minutes")
        
        while True:
            try:
                await self.process_news_cycle()
                logger.info(f"Waiting {interval_minutes} minutes until next cycle...")
                await asyncio.sleep(interval_minutes * 60)
            except KeyboardInterrupt:
                logger.info("Received interrupt signal. Stopping...")
                break
            except Exception as e:
                logger.error(f"Error in scheduled run: {e}")
                await asyncio.sleep(300)  # Wait 5 minutes before retrying
    
    def run_web_server(self):
        """Start the web server"""
        logger.info("Starting web server...")
        self.web_server.run(
            host=self.config['web']['host'],
            port=self.config['web']['port'],
            debug=self.config['web']['debug']
        )
    
    def cleanup(self):
        """Cleanup resources"""
        if self.executor:
            self.executor.shutdown(wait=True)
        if self.db:
            self.db.close()

async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Voice-Based Multilingual News System")
    parser.add_argument("--mode", choices=["once", "scheduled", "web"], 
                       default="once", help="Run mode")
    parser.add_argument("--interval", type=int, default=60, 
                       help="Interval in minutes for scheduled mode")
    parser.add_argument("--config", default="config/config.json",
                       help="Configuration file path")
    
    args = parser.parse_args()
    
    # Create system instance
    system = VoiceNewsSystem(args.config)
    
    try:
        if args.mode == "once":
            # Run once and exit
            result = await system.process_news_cycle()
            print(f"Processed {len(result['articles'])} articles")
            print(f"Generated {len(result['audio_files'])} audio files")
            
        elif args.mode == "scheduled":
            # Run on schedule
            await system.run_scheduled(args.interval)
            
        elif args.mode == "web":
            # Start web server
            system.run_web_server()
            
    except KeyboardInterrupt:
        logger.info("Application interrupted by user")
    except Exception as e:
        logger.error(f"Application error: {e}")
        raise
    finally:
        system.cleanup()

if __name__ == "__main__":
    # Ensure event loop compatibility
    try:
        asyncio.run(main())
    except RuntimeError:
        # For Jupyter notebooks or other environments
        loop = asyncio.get_event_loop()
        loop.run_until_complete(main())