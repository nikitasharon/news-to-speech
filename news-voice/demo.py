# demo.py - Simple Demo Version with Minimal Dependencies
"""
Simplified Voice News System Demo
=================================

A minimal version that works with basic dependencies to test the core functionality.
This version uses only built-in Python libraries and minimal external dependencies.

Usage:
    python demo.py
"""

import os
import json
import logging
import asyncio
import hashlib
from datetime import datetime
from typing import List, Dict, Optional
from urllib.request import urlopen
from urllib.parse import urljoin
import xml.etree.ElementTree as ET
import re
import time

# Simple HTTP server
from http.server import HTTPServer, SimpleHTTPRequestHandler
import socketserver
import threading

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class SimpleFeedParser:
    """Simple RSS feed parser using built-in XML parser"""
    
    @staticmethod
    def parse_feed(feed_url: str) -> List[Dict]:
        """Parse RSS feed and extract articles"""
        articles = []
        
        try:
            logger.info(f"Fetching RSS feed: {feed_url}")
            
            # Fetch RSS content
            with urlopen(feed_url, timeout=30) as response:
                content = response.read().decode('utf-8')
            
            # Parse XML
            root = ET.fromstring(content)
            
            # Find items (works for both RSS and Atom feeds)
            items = root.findall('.//item') or root.findall('.//{http://www.w3.org/2005/Atom}entry')
            
            for item in items:
                title = ""
                link = ""
                description = ""
                pub_date = ""
                
                # Extract data based on feed type
                if item.find('title') is not None:
                    title = item.find('title').text or ""
                elif item.find('{http://www.w3.org/2005/Atom}title') is not None:
                    title = item.find('{http://www.w3.org/2005/Atom}title').text or ""
                
                if item.find('link') is not None:
                    link = item.find('link').text or ""
                elif item.find('{http://www.w3.org/2005/Atom}link') is not None:
                    link_elem = item.find('{http://www.w3.org/2005/Atom}link')
                    link = link_elem.get('href', '') if link_elem is not None else ""
                
                if item.find('description') is not None:
                    description = item.find('description').text or ""
                elif item.find('{http://www.w3.org/2005/Atom}summary') is not None:
                    description = item.find('{http://www.w3.org/2005/Atom}summary').text or ""
                
                if item.find('pubDate') is not None:
                    pub_date = item.find('pubDate').text or ""
                elif item.find('{http://www.w3.org/2005/Atom}published') is not None:
                    pub_date = item.find('{http://www.w3.org/2005/Atom}published').text or ""
                
                if title and description:
                    # Clean HTML tags from description
                    description = re.sub(r'<[^>]+>', '', description)
                    
                    article = {
                        'title': title.strip(),
                        'url': link.strip(),
                        'content': description.strip(),
                        'published_date': pub_date.strip(),
                        'source_feed': feed_url,
                        'content_hash': hashlib.md5((title + description).encode()).hexdigest()
                    }
                    articles.append(article)
            
            logger.info(f"Parsed {len(articles)} articles from {feed_url}")
            
        except Exception as e:
            logger.error(f"Error parsing feed {feed_url}: {e}")
        
        return articles

class SimpleSummarizer:
    """Simple extractive summarizer using built-in functions"""
    
    @staticmethod
    def summarize(text: str, max_sentences: int = 3) -> str:
        """Create simple extractive summary"""
        try:
            # Split into sentences
            sentences = re.split(r'[.!?]+', text)
            sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
            
            if len(sentences) <= max_sentences:
                return text
            
            # Simple sentence scoring based on word frequency
            word_freq = {}
            words = re.findall(r'\b\w+\b', text.lower())
            
            for word in words:
                if len(word) > 3:  # Ignore short words
                    word_freq[word] = word_freq.get(word, 0) + 1
            
            # Score sentences
            sentence_scores = []
            for sentence in sentences:
                score = 0
                sentence_words = re.findall(r'\b\w+\b', sentence.lower())
                for word in sentence_words:
                    if word in word_freq:
                        score += word_freq[word]
                sentence_scores.append((sentence, score))
            
            # Get top sentences
            top_sentences = sorted(sentence_scores, key=lambda x: x[1], reverse=True)[:max_sentences]
            
            # Sort by original order and combine
            summary_sentences = []
            for sentence in sentences:
                if any(sentence == s[0] for s in top_sentences):
                    summary_sentences.append(sentence)
            
            summary = '. '.join(summary_sentences) + '.'
            
            # Limit length
            words = summary.split()
            if len(words) > 100:
                summary = ' '.join(words[:100]) + '...'
            
            return summary
            
        except Exception as e:
            logger.error(f"Summarization error: {e}")
            # Fallback: first 2 sentences
            sentences = re.split(r'[.!?]+', text)
            return '. '.join(sentences[:2]) + '.'

class SimpleTranslator:
    """Mock translator that creates sample translations"""
    
    def __init__(self):
        # Sample translations for demo
        self.sample_translations = {
            'hi': 'यह एक समाचार सारांश है।',
            'fr': 'Ceci est un résumé de nouvelles.',
            'de': 'Dies ist eine Nachrichtenzusammenfassung.',
            'es': 'Este es un resumen de noticias.'
        }
    
    def translate(self, text: str, target_languages: List[str]) -> Dict[str, str]:
        """Create sample translations"""
        translations = {}
        
        for lang in target_languages:
            if lang in self.sample_translations:
                # Create a basic translation by prefixing sample text
                translations[lang] = f"{self.sample_translations[lang]} {text[:50]}..."
            else:
                translations[lang] = f"[{lang.upper()}] {text[:50]}..."
        
        return translations

class SimpleWebServer:
    """Simple web server using built-in HTTP server"""
    
    def __init__(self, port: int = 8000):
        self.port = port
        self.articles = []
        
    def update_articles(self, articles: List[Dict]):
        """Update articles data"""
        self.articles = articles
        
        # Create simple HTML file
        self.create_html_page()
    
    def create_html_page(self):
        """Create simple HTML page"""
        html_content = f"""<!DOCTYPE html>
<html>
<head>
    <title>Voice News System - Demo</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; }}
        .article {{ border: 1px solid #ddd; margin: 20px 0; padding: 20px; }}
        .title {{ font-size: 1.2em; font-weight: bold; color: #333; }}
        .meta {{ color: #666; font-size: 0.9em; margin: 10px 0; }}
        .summary {{ margin: 15px 0; line-height: 1.5; }}
        .translations {{ background: #f5f5f5; padding: 15px; margin: 10px 0; }}
        .translation {{ margin: 10px 0; }}
        .lang-code {{ font-weight: bold; color: #0066cc; }}
        .header {{ background: #0066cc; color: white; padding: 20px; margin: -40px -40px 30px -40px; }}
        .status {{ background: #e8f5e8; padding: 15px; margin: 20px 0; border-radius: 5px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🎙️ Voice News System - Demo</h1>
        <p>Multilingual News Summarization and Delivery</p>
    </div>
    
    <div class="status">
        <h3>📊 System Status</h3>
        <p><strong>Total Articles:</strong> {len(self.articles)}</p>
        <p><strong>Last Update:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        <p><strong>Status:</strong> Demo Mode (Limited Dependencies)</p>
    </div>
    
    <h2>📰 Latest News Articles</h2>
"""

        if self.articles:
            for i, article in enumerate(self.articles[:5]):  # Show first 5
                html_content += f"""
    <div class="article">
        <div class="title">{article.get('title', 'No title')}</div>
        <div class="meta">
            🌐 Source: {article.get('source_feed', 'Unknown')} | 
            📅 Published: {article.get('published_date', 'Unknown')}
        </div>
        <div class="summary">
            <strong>Summary:</strong><br>
            {article.get('summary', 'No summary available')}
        </div>
        
        <div class="translations">
            <h4>🌍 Translations (Demo):</h4>
"""
                
                translations = article.get('translations', {})
                for lang_code, translation in translations.items():
                    lang_names = {'hi': 'Hindi', 'fr': 'French', 'de': 'German', 'es': 'Spanish'}
                    lang_name = lang_names.get(lang_code, lang_code.upper())
                    html_content += f"""
            <div class="translation">
                <span class="lang-code">{lang_name} ({lang_code.upper()}):</span><br>
                {translation}
            </div>"""
                
                html_content += """
        </div>
        
        <div style="margin-top: 15px;">
            <strong>🔗 Original:</strong> <a href="{}" target="_blank">Read full article</a>
        </div>
    </div>""".format(article.get('url', '#'))
        else:
            html_content += """
    <div class="article">
        <p>No articles available yet. The system may still be processing feeds.</p>
        <p>Check the terminal for processing status.</p>
    </div>"""
        
        html_content += """
    
    <div style="margin-top: 40px; padding: 20px; background: #f0f0f0;">
        <h3>🔧 Next Steps</h3>
        <ol>
            <li>Install full dependencies: <code>pip install -r requirements.txt</code></li>
            <li>Run full system: <code>python main.py --mode=web</code></li>
            <li>This will enable AI summarization, real translation, and audio generation</li>
        </ol>
    </div>
    
</body>
</html>"""
        
        # Save HTML file
        with open('demo_output.html', 'w', encoding='utf-8') as f:
            f.write(html_content)
    
    def run(self):
        """Start simple web server"""
        try:
            print(f"\n🌐 Starting demo web server on port {self.port}")
            print(f"📂 Open this file in your browser: file://{os.path.abspath('demo_output.html')}")
            print("⚠️  This is a demo version. Install full dependencies for complete functionality.")
            
        except Exception as e:
            logger.error(f"Error starting web server: {e}")

class VoiceNewsDemo:
    """Simplified demo version of the Voice News System"""
    
    def __init__(self):
        self.feed_parser = SimpleFeedParser()
        self.summarizer = SimpleSummarizer()
        self.translator = SimpleTranslator()
        self.web_server = SimpleWebServer()
        
        # Default RSS feeds
        self.rss_feeds = [
            "http://feeds.bbci.co.uk/news/world/rss.xml",
            "http://rss.cnn.com/rss/edition.rss",
            "https://feeds.npr.org/1001/rss.xml"
        ]
    
    async def process_news(self) -> List[Dict]:
        """Process news articles (simplified version)"""
        all_articles = []
        
        logger.info("🚀 Starting simplified news processing...")
        
        # Process each feed
        for feed_url in self.rss_feeds:
            try:
                articles = self.feed_parser.parse_feed(feed_url)
                
                for article in articles[:2]:  # Limit to 2 articles per feed for demo
                    # Generate summary
                    article['summary'] = self.summarizer.summarize(article['content'])
                    
                    # Generate translations
                    translations = self.translator.translate(
                        article['summary'], 
                        ['hi', 'fr', 'de', 'es']
                    )
                    article['translations'] = translations
                    
                    all_articles.append(article)
                
                logger.info(f"Processed {len(articles)} articles from {feed_url}")
                
            except Exception as e:
                logger.error(f"Error processing {feed_url}: {e}")
                continue
        
        logger.info(f"✅ Processed {len(all_articles)} articles total")
        return all_articles
    
    def run_demo(self):
        """Run the demo"""
        print("🎙️ Voice News System - Demo Version")
        print("=" * 50)
        print("This demo uses minimal dependencies to show core functionality.")
        print("For full AI features, install all dependencies from requirements.txt")
        print("=" * 50)
        
        try:
            # Process news
            articles = asyncio.run(self.process_news())
            
            if articles:
                # Update web server
                self.web_server.update_articles(articles)
                
                # Show results
                print(f"\n📰 Successfully processed {len(articles)} articles:")
                for i, article in enumerate(articles, 1):
                    print(f"{i}. {article['title'][:60]}...")
                
                # Start web server
                self.web_server.run()
                
                # Show summary in terminal
                print(f"\n📋 Demo Summary:")
                print(f"  - Articles processed: {len(articles)}")
                print(f"  - Demo HTML created: demo_output.html")
                print(f"  - Open demo_output.html in your browser to view results")
                
            else:
                print("❌ No articles were processed. Check your internet connection.")
        
        except Exception as e:
            logger.error(f"Demo error: {e}")
            print(f"❌ Demo failed: {e}")

def main():
    """Main demo function"""
    # Test dependencies first
    print("🔍 Testing dependencies...")
    
    required_modules = ['json', 'logging', 'asyncio', 'hashlib', 'xml.etree.ElementTree']
    missing_modules = []
    
    for module in required_modules:
        try:
            __import__(module)
            print(f"  ✅ {module}")
        except ImportError:
            missing_modules.append(module)
            print(f"  ❌ {module}")
    
    if missing_modules:
        print(f"\n❌ Missing required modules: {missing_modules}")
        return
    
    # Run demo
    demo = VoiceNewsDemo()
    demo.run_demo()

if __name__ == "__main__":
    main()