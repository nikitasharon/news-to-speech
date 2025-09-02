# modules/database.py - Database Manager Module
"""
Database Manager Module
=======================

Handles database operations for the Voice News System.
Provides PostgreSQL integration with SQLAlchemy ORM.

Features:
- Article storage and retrieval
- Translation and audio file tracking
- System metrics and analytics
- Data archiving and cleanup
"""

import logging
import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
import json
import threading

# Database dependencies
try:
    from sqlalchemy import (
        create_engine, Column, Integer, String, Text, DateTime, 
        Boolean, JSON, Float, ForeignKey, Index
    )
    from sqlalchemy.ext.declarative import declarative_base
    from sqlalchemy.orm import sessionmaker, relationship, Session
    from sqlalchemy.dialects.postgresql import UUID
    import uuid
    SQLALCHEMY_AVAILABLE = True
except ImportError:
    SQLALCHEMY_AVAILABLE = False

logger = logging.getLogger(__name__)

# Database Models
if SQLALCHEMY_AVAILABLE:
    Base = declarative_base()

    class Article(Base):
        """Article database model"""
        __tablename__ = 'articles'
        
        id = Column(Integer, primary_key=True)
        uuid = Column(UUID(as_uuid=True), default=uuid.uuid4, unique=True, nullable=False)
        title = Column(String(500), nullable=False)
        url = Column(String(1000), nullable=False, unique=True)
        content = Column(Text)
        summary = Column(Text)
        description = Column(Text)
        content_hash = Column(String(32), unique=True, nullable=False)
        
        # Metadata
        published_date = Column(DateTime)
        scraped_at = Column(DateTime, default=datetime.utcnow)
        updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
        source_feed = Column(String(500))
        source_domain = Column(String(100))
        word_count = Column(Integer, default=0)
        
        # Processing status
        is_summarized = Column(Boolean, default=False)
        is_translated = Column(Boolean, default=False)
        has_audio = Column(Boolean, default=False)
        
        # Relationships
        translations = relationship("Translation", back_populates="article", cascade="all, delete-orphan")
        audio_files = relationship("AudioFile", back_populates="article", cascade="all, delete-orphan")
        
        # Indexes for performance
        __table_args__ = (
            Index('idx_published_date', 'published_date'),
            Index('idx_source_domain', 'source_domain'),
            Index('idx_scraped_at', 'scraped_at'),
        )

    class Translation(Base):
        """Translation database model"""
        __tablename__ = 'translations'
        
        id = Column(Integer, primary_key=True)
        article_id = Column(Integer, ForeignKey('articles.id'), nullable=False)
        language_code = Column(String(5), nullable=False)
        language_name = Column(String(50))
        translated_text = Column(Text, nullable=False)
        translation_service = Column(String(50))
        created_at = Column(DateTime, default=datetime.utcnow)
        
        # Relationship
        article = relationship("Article", back_populates="translations")
        audio_file = relationship("AudioFile", back_populates="translation", uselist=False)

    class AudioFile(Base):
        """Audio file database model"""
        __tablename__ = 'audio_files'
        
        id = Column(Integer, primary_key=True)
        article_id = Column(Integer, ForeignKey('articles.id'), nullable=False)
        translation_id = Column(Integer, ForeignKey('translations.id'), nullable=True)
        
        filename = Column(String(255), nullable=False)
        file_path = Column(String(500), nullable=False)
        language_code = Column(String(5), nullable=False)
        file_size_bytes = Column(Integer)
        duration_seconds = Column(Float)
        audio_format = Column(String(10))
        tts_service = Column(String(50))
        
        created_at = Column(DateTime, default=datetime.utcnow)
        
        # Relationships
        article = relationship("Article", back_populates="audio_files")
        translation = relationship("Translation", back_populates="audio_file")

    class SystemMetrics(Base):
        """System metrics database model"""
        __tablename__ = 'system_metrics'
        
        id = Column(Integer, primary_key=True)
        timestamp = Column(DateTime, default=datetime.utcnow)
        metric_name = Column(String(100), nullable=False)
        metric_value = Column(Float)
        metadata_info = Column(JSON)

else:
    # Dummy classes if SQLAlchemy is not available
    Base = None
    Article = None
    Translation = None
    AudioFile = None
    SystemMetrics = None

class DatabaseManager:
    """
    Database manager for the Voice News System
    """
    
    def __init__(self, config: Dict):
        """
        Initialize database manager
        
        Args:
            config: Database configuration
        """
        self.config = config
        self.connection_string = config.get('connection_string')
        self.enabled = config.get('enabled', False) and SQLALCHEMY_AVAILABLE
        
        self.engine = None
        self.SessionLocal = None
        self._db_lock = threading.Lock()
        
        if not self.enabled:
            logger.warning("Database disabled or SQLAlchemy not available")
            return
        
        if not self.connection_string:
            logger.error("Database connection string not provided")
            self.enabled = False
            return
        
        try:
            self._initialize_database()
            logger.info("Database manager initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            self.enabled = False
    
    def _initialize_database(self):
        """Initialize database connection and tables"""
        if not SQLALCHEMY_AVAILABLE:
            raise ImportError("SQLAlchemy not available")
        
        # Create engine
        self.engine = create_engine(
            self.connection_string,
            pool_size=10,
            max_overflow=20,
            pool_pre_ping=True,
            echo=self.config.get('debug', False)
        )
        
        # Create tables
        Base.metadata.create_all(bind=self.engine)
        
        # Create session factory
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        
        logger.info("Database tables created/verified")
    
    def get_session(self) -> Optional[Session]:
        """Get database session"""
        if not self.enabled:
            return None
        return self.SessionLocal()
    
    async def save_article(self, article_data: Dict) -> Optional[int]:
        """
        Save article to database
        
        Args:
            article_data: Article data dictionary
            
        Returns:
            Article ID if successful, None otherwise
        """
        if not self.enabled:
            return None
        
        try:
            with self._db_lock:
                session = self.get_session()
                
                # Check if article already exists
                existing_article = session.query(Article).filter_by(
                    content_hash=article_data.get('content_hash')
                ).first()
                
                if existing_article:
                    logger.debug(f"Article already exists: {article_data['title']}")
                    return existing_article.id
                
                # Create new article
                article = Article(
                    title=article_data['title'],
                    url=article_data['url'],
                    content=article_data.get('content', ''),
                    summary=article_data.get('summary', ''),
                    description=article_data.get('description', ''),
                    content_hash=article_data.get('content_hash', ''),
                    published_date=article_data.get('published_date'),
                    source_feed=article_data.get('source_feed', ''),
                    source_domain=article_data.get('source_domain', ''),
                    word_count=article_data.get('word_count', 0),
                    is_summarized=bool(article_data.get('summary')),
                    is_translated=bool(article_data.get('translations')),
                    has_audio=bool(article_data.get('audio_files'))
                )
                
                session.add(article)
                session.commit()
                
                article_id = article.id
                logger.info(f"Saved article to database: {article_data['title']}")
                
                session.close()
                return article_id
                
        except Exception as e:
            logger.error(f"Error saving article: {e}")
            if session:
                session.rollback()
                session.close()
            return None
    
    async def save_translations(self, article_id: int, translations: Dict[str, str], service: str = 'unknown') -> bool:
        """
        Save translations for an article
        
        Args:
            article_id: Article database ID
            translations: Dictionary of language code -> translation text
            service: Translation service used
            
        Returns:
            True if successful
        """
        if not self.enabled:
            return False
        
        try:
            with self._db_lock:
                session = self.get_session()
                
                for lang_code, translated_text in translations.items():
                    # Check if translation already exists
                    existing_translation = session.query(Translation).filter_by(
                        article_id=article_id,
                        language_code=lang_code
                    ).first()
                    
                    if existing_translation:
                        # Update existing translation
                        existing_translation.translated_text = translated_text
                        existing_translation.translation_service = service
                    else:
                        # Create new translation
                        translation = Translation(
                            article_id=article_id,
                            language_code=lang_code,
                            translated_text=translated_text,
                            translation_service=service
                        )
                        session.add(translation)
                
                # Update article status
                article = session.query(Article).get(article_id)
                if article:
                    article.is_translated = True
                
                session.commit()
                session.close()
                
                logger.info(f"Saved {len(translations)} translations for article {article_id}")
                return True
                
        except Exception as e:
            logger.error(f"Error saving translations: {e}")
            if session:
                session.rollback()
                session.close()
            return False
    
    async def save_audio_files(self, article_id: int, audio_files: List[Dict]) -> bool:
        """
        Save audio file records to database
        
        Args:
            article_id: Article database ID
            audio_files: List of audio file information dictionaries
            
        Returns:
            True if successful
        """
        if not self.enabled:
            return False
        
        try:
            with self._db_lock:
                session = self.get_session()
                
                for audio_info in audio_files:
                    # Check if audio file already exists
                    existing_audio = session.query(AudioFile).filter_by(
                        article_id=article_id,
                        filename=audio_info.get('filename', '')
                    ).first()
                    
                    if not existing_audio:
                        # Get translation ID if available
                        translation_id = None
                        if audio_info.get('language_code'):
                            translation = session.query(Translation).filter_by(
                                article_id=article_id,
                                language_code=audio_info['language_code']
                            ).first()
                            if translation:
                                translation_id = translation.id
                        
                        audio_file = AudioFile(
                            article_id=article_id,
                            translation_id=translation_id,
                            filename=audio_info.get('filename', ''),
                            file_path=audio_info.get('file_path', ''),
                            language_code=audio_info.get('language_code', 'en'),
                            file_size_bytes=audio_info.get('file_size_bytes', 0),
                            duration_seconds=audio_info.get('duration_seconds', 0),
                            audio_format=audio_info.get('audio_format', 'mp3'),
                            tts_service=audio_info.get('tts_service', 'unknown')
                        )
                        session.add(audio_file)
                
                # Update article status
                article = session.query(Article).get(article_id)
                if article:
                    article.has_audio = True
                
                session.commit()
                session.close()
                
                logger.info(f"Saved {len(audio_files)} audio file records for article {article_id}")
                return True
                
        except Exception as e:
            logger.error(f"Error saving audio files: {e}")
            if session:
                session.rollback()
                session.close()
            return False
    
    async def save_articles(self, articles: List[Dict]) -> bool:
        """
        Save multiple articles with their translations and audio files
        
        Args:
            articles: List of article dictionaries
            
        Returns:
            True if successful
        """
        if not self.enabled:
            return False
        
        success_count = 0
        
        for article_data in articles:
            try:
                # Save article
                article_id = await self.save_article(article_data)
                
                if article_id:
                    # Save translations
                    translations = article_data.get('translations', {})
                    if translations:
                        await self.save_translations(article_id, translations)
                    
                    # Save audio files
                    audio_files = article_data.get('audio_files', [])
                    if audio_files:
                        # Convert file paths to audio info dictionaries
                        audio_info_list = []
                        for file_path in audio_files:
                            filename = file_path.split('/')[-1]
                            lang_code = 'en'  # Default
                            
                            # Try to extract language from filename
                            if '_' in filename:
                                parts = filename.split('_')
                                if len(parts) >= 2:
                                    lang_code = parts[-2]
                            
                            audio_info = {
                                'filename': filename,
                                'file_path': file_path,
                                'language_code': lang_code,
                                'tts_service': 'gtts'  # Default
                            }
                            audio_info_list.append(audio_info)
                        
                        await self.save_audio_files(article_id, audio_info_list)
                    
                    success_count += 1
                
            except Exception as e:
                logger.error(f"Error saving article '{article_data.get('title', 'Unknown')}': {e}")
                continue
        
        logger.info(f"Successfully saved {success_count}/{len(articles)} articles to database")
        return success_count > 0
    
    def get_recent_articles(self, limit: int = 10) -> List[Dict]:
        """
        Get recent articles from database
        
        Args:
            limit: Maximum number of articles to return
            
        Returns:
            List of article dictionaries
        """
        if not self.enabled:
            return []
        
        try:
            session = self.get_session()
            
            articles = session.query(Article)\
                .order_by(Article.published_date.desc())\
                .limit(limit)\
                .all()
            
            result = []
            for article in articles:
                article_dict = {
                    'id': article.id,
                    'title': article.title,
                    'url': article.url,
                    'content': article.content,
                    'summary': article.summary,
                    'description': article.description,
                    'published_date': article.published_date,
                    'source_domain': article.source_domain,
                    'word_count': article.word_count,
                    'translations': {},
                    'audio_files': []
                }
                
                # Add translations
                for translation in article.translations:
                    article_dict['translations'][translation.language_code] = translation.translated_text
                
                # Add audio files
                for audio_file in article.audio_files:
                    article_dict['audio_files'].append(audio_file.file_path)
                
                result.append(article_dict)
            
            session.close()
            return result
            
        except Exception as e:
            logger.error(f"Error retrieving recent articles: {e}")
            return []
    
    def get_database_stats(self) -> Dict:
        """
        Get database statistics
        
        Returns:
            Dictionary with database statistics
        """
        if not self.enabled:
            return {'enabled': False}
        
        try:
            session = self.get_session()
            
            total_articles = session.query(Article).count()
            total_translations = session.query(Translation).count()
            total_audio_files = session.query(AudioFile).count()
            
            # Get recent activity
            today = datetime.now().date()
            articles_today = session.query(Article)\
                .filter(Article.scraped_at >= today)\
                .count()
            
            # Get language distribution
            language_stats = session.query(Translation.language_code)\
                .distinct()\
                .all()
            
            session.close()
            
            return {
                'enabled': True,
                'total_articles': total_articles,
                'total_translations': total_translations,
                'total_audio_files': total_audio_files,
                'articles_today': articles_today,
                'supported_languages': [lang[0] for lang in language_stats]
            }
            
        except Exception as e:
            logger.error(f"Error getting database stats: {e}")
            return {'enabled': False, 'error': str(e)}
    
    def cleanup_old_data(self, days: int = 30) -> int:
        """
        Clean up old data from database
        
        Args:
            days: Number of days to keep
            
        Returns:
            Number of records deleted
        """
        if not self.enabled:
            return 0
        
        try:
            cutoff_date = datetime.now() - timedelta(days=days)
            
            session = self.get_session()
            
            # Delete old articles and related data (cascading)
            deleted_count = session.query(Article)\
                .filter(Article.published_date < cutoff_date)\
                .delete()
            
            session.commit()
            session.close()
            
            logger.info(f"Cleaned up {deleted_count} old articles from database")
            return deleted_count
            
        except Exception as e:
            logger.error(f"Error cleaning up old data: {e}")
            if session:
                session.rollback()
                session.close()
            return 0
    
    def close(self):
        """Close database connections"""
        if self.engine:
            self.engine.dispose()
            logger.info("Database connections closed")

# Utility functions for testing
def test_database():
    """Test database functionality"""
    config = {
        'enabled': True,
        'connection_string': 'sqlite:///test_voice_news.db',  # SQLite for testing
        'debug': True
    }
    
    db = DatabaseManager(config)
    
    if not db.enabled:
        print("Database not enabled or SQLAlchemy not available")
        return
    
    # Test data
    sample_article = {
        'title': 'Test Article',
        'url': 'https://example.com/test',
        'content': 'This is a test article content.',
        'summary': 'This is a test summary.',
        'description': 'Test description.',
        'content_hash': 'test_hash_123',
        'published_date': datetime.now(),
        'source_domain': 'example.com',
        'word_count': 10,
        'translations': {
            'fr': 'Ceci est un résumé de test.',
            'es': 'Este es un resumen de prueba.'
        },
        'audio_files': [
            'test_audio_en.mp3',
            'test_audio_fr.mp3'
        ]
    }
    
    print("Testing database operations...")
    
    # Test saving article
    article_id = asyncio.run(db.save_article(sample_article))
    print(f"Saved article with ID: {article_id}")
    
    if article_id:
        # Test saving translations
        success = asyncio.run(db.save_translations(article_id, sample_article['translations']))
        print(f"Saved translations: {success}")
        
        # Test saving audio files
        audio_info = [
            {'filename': 'test_en.mp3', 'file_path': 'output/test_en.mp3', 'language_code': 'en'},
            {'filename': 'test_fr.mp3', 'file_path': 'output/test_fr.mp3', 'language_code': 'fr'}
        ]
        success = asyncio.run(db.save_audio_files(article_id, audio_info))
        print(f"Saved audio files: {success}")
    
    # Test retrieval
    recent_articles = db.get_recent_articles(5)
    print(f"Retrieved {len(recent_articles)} recent articles")
    
    # Test stats
    stats = db.get_database_stats()
    print(f"Database stats: {stats}")
    
    db.close()
    print("Database test completed")

if __name__ == "__main__":
    # Test the database
    test_database()