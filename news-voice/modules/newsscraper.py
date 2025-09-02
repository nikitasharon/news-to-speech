# modules/news_scraper.py - News Article Scraping Module
"""
News Scraper Module
===================

Handles scraping news articles from RSS feeds and news APIs.
Supports multiple sources and formats.

Features:
- RSS feed parsing with feedparser
- Article content extraction with newspaper3k
- Duplicate detection and filtering
- Rate limiting and error handling
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import aiohttp
import feedparser
from newspaper import Article, ArticleException
from urllib.parse import urljoin, urlparse
import hashlib
import time
import random

logger = logging.getLogger(__name__)

class NewsScraper:
    """
    News scraper that aggregates articles from multiple RSS feeds
    """
    
    def __init__(self, rss_feeds: List[str]):
        """
        Initialize scraper with RSS feed URLs
        
        Args:
            rss_feeds: List of RSS feed URLs to scrape
        """
        self.rss_feeds = rss_feeds
        self.seen_articles = set()  # Track duplicates by content hash
        self.session = None
        
        # Rate limiting settings
        self.request_delay = 1  # Seconds between requests
        self.max_retries = 3
        
        logger.info(f"Initialized NewsScraper with {len(rss_feeds)} feeds")
    
    async def __aenter__(self):
        """Async context manager entry"""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30),
            headers={'User-Agent': 'Voice-News-Summarizer/1.0'}
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
    
    async def scrape_rss_feed(self, feed_url: str) -> List[Dict]:
        """
        Scrape articles from a single RSS feed
        
        Args:
            feed_url: RSS feed URL
            
        Returns:
            List of article dictionaries
        """
        articles = []
        
        try:
            logger.info(f"Scraping RSS feed: {feed_url}")
            
            # Parse RSS feed
            if self.session:
                async with self.session.get(feed_url) as response:
                    if response.status == 200:
                        content = await response.text()
                        feed = feedparser.parse(content)
                    else:
                        logger.error(f"Failed to fetch RSS feed {feed_url}: Status {response.status}")
                        return articles
            else:
                # Fallback for non-async usage
                feed = feedparser.parse(feed_url)
            
            if feed.bozo:
                logger.warning(f"RSS feed {feed_url} has parsing issues")
            
            # Process each entry
            for entry in feed.entries:
                try:
                    article_data = await self._process_rss_entry(entry, feed_url)
                    if article_data and self._is_recent_and_unique(article_data):
                        articles.append(article_data)
                        
                    # Rate limiting
                    await asyncio.sleep(self.request_delay + random.uniform(0, 0.5))
                    
                except Exception as e:
                    logger.error(f"Error processing RSS entry: {e}")
                    continue
            
            logger.info(f"Successfully scraped {len(articles)} articles from {feed_url}")
            
        except Exception as e:
            logger.error(f"Error scraping RSS feed {feed_url}: {e}")
        
        return articles
    
    async def _process_rss_entry(self, entry, feed_url: str) -> Optional[Dict]:
        """
        Process a single RSS entry and extract full article content
        
        Args:
            entry: RSS feed entry from feedparser
            feed_url: Source RSS feed URL
            
        Returns:
            Article dictionary or None if processing fails
        """
        try:
            # Extract basic information from RSS entry
            title = entry.get('title', '').strip()
            link = entry.get('link', '').strip()
            description = entry.get('description', '').strip()
            published = entry.get('published', '')
            
            if not title or not link:
                logger.warning("RSS entry missing title or link")
                return None
            
            # Parse published date
            published_date = None
            if published:
                try:
                    from dateutil import parser as date_parser
                    published_date = date_parser.parse(published)
                except:
                    published_date = datetime.now()
            else:
                published_date = datetime.now()
            
            # Extract full article content using newspaper3k
            full_content = await self._extract_article_content(link)
            
            # Use description as fallback if content extraction fails
            content = full_content if full_content else description
            
            if not content or len(content.strip()) < 100:
                logger.warning(f"Insufficient content for article: {title}")
                return None
            
            article_data = {
                'title': title,
                'url': link,
                'content': content,
                'description': description,
                'published_date': published_date,
                'source_feed': feed_url,
                'source_domain': self._get_domain(link),
                'scraped_at': datetime.now(),
                'word_count': len(content.split()),
                'content_hash': self._get_content_hash(title + content)
            }
            
            return article_data
            
        except Exception as e:
            logger.error(f"Error processing RSS entry: {e}")
            return None
    
    async def _extract_article_content(self, url: str) -> Optional[str]:
        """
        Extract full article content using newspaper3k
        
        Args:
            url: Article URL
            
        Returns:
            Article text content or None
        """
        retries = 0
        while retries < self.max_retries:
            try:
                article = Article(url)                
                # Download and parse
                article.download()
                article.parse()
                
                # Validate content
                if article.text and len(article.text.strip()) > 100:
                    return article.text.strip()
                else:
                    logger.warning(f"Insufficient article content from {url}")
                    return None
                    
            except ArticleException as e:
                logger.warning(f"Article extraction failed for {url}: {e}")
                return None
            except Exception as e:
                retries += 1
                if retries >= self.max_retries:
                    logger.error(f"Failed to extract content from {url} after {self.max_retries} retries: {e}")
                    return None
                
                # Wait before retry
                await asyncio.sleep(2 * retries)
    
    def _is_recent_and_unique(self, article: Dict) -> bool:
        """
        Check if article is recent and unique
        
        Args:
            article: Article dictionary
            
        Returns:
            True if article should be processed
        """
        # Check if content is unique
        content_hash = article.get('content_hash')
        if content_hash in self.seen_articles:
            return False
        
        # Check if article is recent (within last 24 hours)
        published_date = article.get('published_date')
        if published_date:
            time_diff = datetime.now() - published_date.replace(tzinfo=None)
            if time_diff > timedelta(hours=24):
                logger.debug(f"Skipping old article: {article['title']}")
                return False
        
        # Add to seen set
        self.seen_articles.add(content_hash)
        return True
    
    def _get_content_hash(self, content: str) -> str:
        """Generate hash for content deduplication"""
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    
    def _get_domain(self, url: str) -> str:
        """Extract domain from URL"""
        try:
            return urlparse(url).netloc
        except:
            return "unknown"
    
    async def scrape_all_feeds(self) -> List[Dict]:
        """
        Scrape articles from all configured RSS feeds
        
        Returns:
            List of all scraped articles
        """
        all_articles = []
        
        logger.info(f"Starting to scrape {len(self.rss_feeds)} RSS feeds")
        
        # Use context manager for session management
        async with self:
            # Create tasks for concurrent scraping
            tasks = [self.scrape_rss_feed(feed_url) for feed_url in self.rss_feeds]
            
            # Execute tasks concurrently
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Collect results
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.error(f"Error scraping feed {self.rss_feeds[i]}: {result}")
                else:
                    all_articles.extend(result)
        
        # Sort articles by published date (newest first)
        # all_articles.sort(key=lambda x: x.get('published_date', datetime.min), reverse=True)
        
        logger.info(f"Total articles scraped: {len(all_articles)}")
        
        return all_articles
    
    def get_feed_stats(self) -> Dict:
        """
        Get statistics about configured feeds
        
        Returns:
            Dictionary with feed statistics
        """
        return {
            'total_feeds': len(self.rss_feeds),
            'feeds': self.rss_feeds,
            'seen_articles': len(self.seen_articles)
        }

# Utility functions for manual testing
async def test_single_feed(feed_url: str) -> List[Dict]:
    """Test scraping a single RSS feed"""
    scraper = NewsScraper([feed_url])
    articles = await scraper.scrape_all_feeds()
    return articles

async def test_all_feeds() -> List[Dict]:
    """Test scraping with default feeds"""
    default_feeds = [
        "http://feeds.bbci.co.uk/news/world/rss.xml",
        "http://rss.cnn.com/rss/edition.rss", 
        "https://feeds.npr.org/1001/rss.xml",
        "https://feeds.reuters.com/reuters/topNews"
    ]
    
    scraper = NewsScraper(default_feeds)
    articles = await scraper.scrape_all_feeds()
    
    print(f"Scraped {len(articles)} articles")
    for article in articles[:3]:  # Show first 3
        print(f"- {article['title']} ({article['source_domain']})")
        print(f"  Published: {article['published_date']}")
        print(f"  Content length: {len(article['content'])} chars")
        print()
    
    return articles

if __name__ == "__main__":
    # Test the scraper
    asyncio.run(test_all_feeds())