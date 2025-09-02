# modules/web_server.py - Web Server Module
"""
Web Server Module
=================

Flask-based web server for the Voice News System.
Provides web interface to view articles, play audio, and manage the system.

Features:
- Article listing and viewing
- Audio playback interface
- Language switching
- Download functionality
- System status monitoring
- REST API endpoints
"""

import logging
import os
import json
from datetime import datetime
from typing import Dict, List, Optional
import asyncio
import threading

from flask import (
    Flask, render_template, request, jsonify, 
    send_file, redirect, url_for, flash
)
from flask_cors import CORS
import mimetypes

logger = logging.getLogger(__name__)

class NewsWebServer:
    """
    Web server for the Voice News System
    """
    
    def __init__(self, config: Dict):
        """
        Initialize web server with configuration
        
        Args:
            config: Web server configuration
        """
        self.config = config
        self.app = Flask(__name__, 
                        template_folder='../templates',
                        static_folder='../static')
        self.app.secret_key = config.get('secret_key', 'voice-news-secret-key')
        
        # Enable CORS
        CORS(self.app)
        
        # Data storage
        self.articles_data = []
        self.system_status = {
            'last_update': None,
            'total_articles': 0,
            'total_audio_files': 0,
            'available_languages': ['en', 'hi', 'fr', 'de', 'es']
        }
        
        # Thread safety
        self.data_lock = threading.Lock()
        
        # Setup routes
        self._setup_routes()
        
        logger.info("Web server initialized")
    
    def _setup_routes(self):
        """Setup Flask routes"""
        
        @self.app.route('/')
        def index():
            """Main page showing latest articles"""
            with self.data_lock:
                articles = self.articles_data.copy()
            
            # Sort by publication date
            articles.sort(key=lambda x: x.get('published_date', datetime.min), reverse=True)
            
            return render_template('index.html', 
                                 articles=articles[:10],  # Show latest 10
                                 system_status=self.system_status)
        
        @self.app.route('/article/<int:article_id>')
        def article_detail(article_id):
            """Detailed view of a specific article"""
            with self.data_lock:
                if article_id < len(self.articles_data):
                    article = self.articles_data[article_id]
                    return render_template('article_detail.html', 
                                         article=article, 
                                         article_id=article_id)
            
            flash('Article not found', 'error')
            return redirect(url_for('index'))
        
        @self.app.route('/audio/<path:filename>')
        def serve_audio(filename):
            """Serve audio files"""
            try:
                audio_dir = os.path.abspath('output/audio')
                file_path = os.path.join(audio_dir, filename)
                
                if os.path.exists(file_path) and os.path.commonpath([audio_dir, file_path]) == audio_dir:
                    # Set appropriate MIME type
                    if filename.endswith('.mp3'):
                        mimetype = 'audio/mpeg'
                    elif filename.endswith('.wav'):
                        mimetype = 'audio/wav'
                    else:
                        mimetype = 'application/octet-stream'
                    
                    return send_file(file_path, mimetype=mimetype)
                else:
                    return "Audio file not found", 404
            except Exception as e:
                logger.error(f"Error serving audio file {filename}: {e}")
                return "Error serving audio file", 500
        
        @self.app.route('/download/<path:filename>')
        def download_audio(filename):
            """Download audio files"""
            try:
                audio_dir = os.path.abspath('output/audio')
                file_path = os.path.join(audio_dir, filename)
                
                if os.path.exists(file_path) and os.path.commonpath([audio_dir, file_path]) == audio_dir:
                    return send_file(file_path, as_attachment=True)
                else:
                    return "File not found", 404
            except Exception as e:
                logger.error(f"Error downloading file {filename}: {e}")
                return "Error downloading file", 500
        
        @self.app.route('/api/articles')
        def api_articles():
            """REST API endpoint for articles"""
            with self.data_lock:
                articles = self.articles_data.copy()
            
            # Add pagination
            page = request.args.get('page', 1, type=int)
            per_page = request.args.get('per_page', 10, type=int)
            
            start_idx = (page - 1) * per_page
            end_idx = start_idx + per_page
            
            paginated_articles = articles[start_idx:end_idx]
            
            return jsonify({
                'articles': paginated_articles,
                'total': len(articles),
                'page': page,
                'per_page': per_page,
                'pages': (len(articles) + per_page - 1) // per_page
            })
        
        @self.app.route('/api/article/<int:article_id>')
        def api_article_detail(article_id):
            """REST API endpoint for single article"""
            with self.data_lock:
                if article_id < len(self.articles_data):
                    return jsonify(self.articles_data[article_id])
            
            return jsonify({'error': 'Article not found'}), 404
        
        @self.app.route('/api/status')
        def api_status():
            """System status API endpoint"""
            return jsonify(self.system_status)
        
        @self.app.route('/api/languages')
        def api_languages():
            """Available languages API endpoint"""
            return jsonify({
                'languages': self.system_status['available_languages']
            })
        
        @self.app.route('/settings')
        def settings():
            """Settings page"""
            return render_template('settings.html', 
                                 config=self.config,
                                 system_status=self.system_status)
        
        @self.app.route('/about')
        def about():
            """About page"""
            return render_template('about.html')
        
        # Error handlers
        @self.app.errorhandler(404)
        def not_found_error(error):
            return render_template('error.html', 
                                 error_code=404, 
                                 error_message="Page not found"), 404
        
        @self.app.errorhandler(500)
        def internal_error(error):
            return render_template('error.html', 
                                 error_code=500, 
                                 error_message="Internal server error"), 500
    
    def update_articles(self, articles: List[Dict]):
        """
        Update articles data
        
        Args:
            articles: List of article dictionaries
        """
        with self.data_lock:
            self.articles_data = articles
            self.system_status.update({
                'last_update': datetime.now().isoformat(),
                'total_articles': len(articles),
                'total_audio_files': sum(len(article.get('audio_files', [])) for article in articles)
            })
        
        logger.info(f"Updated web server with {len(articles)} articles")
    
    def update_status(self, status_update: Dict):
        """
        Update system status
        
        Args:
            status_update: Status update dictionary
        """
        with self.data_lock:
            self.system_status.update(status_update)
    
    def run(self, host: str = '127.0.0.1', port: int = 5000, debug: bool = False):
        """
        Run the web server
        
        Args:
            host: Host to bind to
            port: Port to bind to
            debug: Enable debug mode
        """
        logger.info(f"Starting web server on http://{host}:{port}")
        
        try:
            self.app.run(host=host, port=port, debug=debug, threaded=True)
        except Exception as e:
            logger.error(f"Error starting web server: {e}")
            raise

# Create HTML templates
def create_templates():
    """Create HTML templates for the web interface"""
    
    # Ensure templates directory exists
    os.makedirs('templates', exist_ok=True)
    
    # Base template
    base_template = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Voice News System{% endblock %}</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <link href="{{ url_for('static', filename='css/style.css') }}" rel="stylesheet">
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-primary">
        <div class="container">
            <a class="navbar-brand" href="{{ url_for('index') }}">
                <i class="fas fa-microphone"></i> Voice News
            </a>
            <div class="navbar-nav ms-auto">
                <a class="nav-link" href="{{ url_for('index') }}">Home</a>
                <a class="nav-link" href="{{ url_for('settings') }}">Settings</a>
                <a class="nav-link" href="{{ url_for('about') }}">About</a>
            </div>
        </div>
    </nav>

    <main class="container mt-4">
        {% with messages = get_flashed_messages(with_categories=true) %}
            {% if messages %}
                {% for category, message in messages %}
                    <div class="alert alert-{{ 'danger' if category == 'error' else 'success' }} alert-dismissible fade show">
                        {{ message }}
                        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                    </div>
                {% endfor %}
            {% endif %}
        {% endwith %}

        {% block content %}{% endblock %}
    </main>

    <footer class="bg-light text-center text-muted py-3 mt-5">
        <div class="container">
            <p>&copy; 2025 Voice News System. Powered by AI.</p>
        </div>
    </footer>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    <script src="{{ url_for('static', filename='js/app.js') }}"></script>
</body>
</html>'''

    # Index template
    index_template = '''{% extends "base.html" %}

{% block content %}
<div class="row">
    <div class="col-md-8">
        <h1>Latest News</h1>
        {% if articles %}
            {% for article in articles %}
            <div class="card mb-3">
                <div class="card-body">
                    <h5 class="card-title">
                        <a href="{{ url_for('article_detail', article_id=loop.index0) }}" class="text-decoration-none">
                            {{ article.title }}
                        </a>
                    </h5>
                    <p class="card-text text-muted small">
                        <i class="fas fa-globe"></i> {{ article.source_domain }}
                        <i class="fas fa-clock ms-2"></i> {{ article.published_date.strftime('%Y-%m-%d %H:%M') if article.published_date else 'Unknown' }}
                    </p>
                    <p class="card-text">{{ article.summary[:200] }}...</p>
                    
                    {% if article.get('audio_files') %}
                    <div class="audio-controls">
                        <h6>Available Audio:</h6>
                        {% for audio_file in article.audio_files %}
                            {% set filename = audio_file.split('/')[-1] %}
                            {% set lang = filename.split('_')[-2] if '_' in filename else 'en' %}
                            <div class="d-inline-block me-2 mb-2">
                                <audio controls class="audio-player">
                                    <source src="{{ url_for('serve_audio', filename=filename) }}" type="audio/mpeg">
                                </audio>
                                <br>
                                <small class="text-muted">{{ lang.upper() }}</small>
                                <a href="{{ url_for('download_audio', filename=filename) }}" class="btn btn-sm btn-outline-primary ms-1">
                                    <i class="fas fa-download"></i>
                                </a>
                            </div>
                        {% endfor %}
                    </div>
                    {% endif %}
                </div>
            </div>
            {% endfor %}
        {% else %}
            <div class="alert alert-info">
                <i class="fas fa-info-circle"></i>
                No articles available. The system may still be processing news feeds.
            </div>
        {% endif %}
    </div>
    
    <div class="col-md-4">
        <div class="card">
            <div class="card-header">
                <h5><i class="fas fa-chart-bar"></i> System Status</h5>
            </div>
            <div class="card-body">
                <p><strong>Total Articles:</strong> {{ system_status.total_articles }}</p>
                <p><strong>Audio Files:</strong> {{ system_status.total_audio_files }}</p>
                <p><strong>Last Update:</strong> 
                    {% if system_status.last_update %}
                        {{ system_status.last_update[:19].replace('T', ' ') }}
                    {% else %}
                        Never
                    {% endif %}
                </p>
                <p><strong>Languages:</strong> {{ system_status.available_languages|join(', ')|upper }}</p>
            </div>
        </div>
    </div>
</div>
{% endblock %}'''

    # Article detail template
    article_detail_template = '''{% extends "base.html" %}

{% block title %}{{ article.title }} - Voice News System{% endblock %}

{% block content %}
<div class="row">
    <div class="col-md-8">
        <nav aria-label="breadcrumb">
            <ol class="breadcrumb">
                <li class="breadcrumb-item"><a href="{{ url_for('index') }}">Home</a></li>
                <li class="breadcrumb-item active">Article</li>
            </ol>
        </nav>

        <article>
            <h1>{{ article.title }}</h1>
            
            <div class="article-meta text-muted mb-3">
                <i class="fas fa-globe"></i> {{ article.source_domain }}
                <i class="fas fa-clock ms-3"></i> {{ article.published_date.strftime('%Y-%m-%d %H:%M') if article.published_date else 'Unknown' }}
                <i class="fas fa-eye ms-3"></i> {{ article.word_count }} words
            </div>

            <div class="card mb-4">
                <div class="card-header">
                    <h5><i class="fas fa-compress-alt"></i> Summary</h5>
                </div>
                <div class="card-body">
                    <p>{{ article.summary }}</p>
                </div>
            </div>

            {% if article.get('translations') %}
            <div class="card mb-4">
                <div class="card-header">
                    <h5><i class="fas fa-language"></i> Translations</h5>
                </div>
                <div class="card-body">
                    {% for lang_code, translation in article.translations.items() %}
                    <div class="mb-3">
                        <h6>{{ lang_code.upper() }}:</h6>
                        <p>{{ translation }}</p>
                    </div>
                    {% endfor %}
                </div>
            </div>
            {% endif %}

            {% if article.get('audio_files') %}
            <div class="card mb-4">
                <div class="card-header">
                    <h5><i class="fas fa-volume-up"></i> Audio Versions</h5>
                </div>
                <div class="card-body">
                    <div class="row">
                        {% for audio_file in article.audio_files %}
                            {% set filename = audio_file.split('/')[-1] %}
                            {% set lang = filename.split('_')[-2] if '_' in filename else 'en' %}
                            <div class="col-md-6 mb-3">
                                <div class="card">
                                    <div class="card-body text-center">
                                        <h6>{{ lang.upper() }}</h6>
                                        <audio controls class="w-100 mb-2">
                                            <source src="{{ url_for('serve_audio', filename=filename) }}" type="audio/mpeg">
                                        </audio>
                                        <a href="{{ url_for('download_audio', filename=filename) }}" class="btn btn-sm btn-primary">
                                            <i class="fas fa-download"></i> Download
                                        </a>
                                    </div>
                                </div>
                            </div>
                        {% endfor %}
                    </div>
                </div>
            </div>
            {% endif %}

            <div class="card">
                <div class="card-header">
                    <h5><i class="fas fa-external-link-alt"></i> Original Article</h5>
                </div>
                <div class="card-body">
                    <p><strong>Source:</strong> <a href="{{ article.url }}" target="_blank">{{ article.url }}</a></p>
                    <p><strong>Description:</strong> {{ article.description }}</p>
                </div>
            </div>
        </article>
    </div>
    
    <div class="col-md-4">
        <div class="position-sticky" style="top: 2rem;">
            <div class="card">
                <div class="card-header">
                    <h5><i class="fas fa-share-alt"></i> Share</h5>
                </div>
                <div class="card-body text-center">
                    <button class="btn btn-outline-primary btn-sm" onclick="copyToClipboard(window.location.href)">
                        <i class="fas fa-copy"></i> Copy Link
                    </button>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}'''

    # Write templates
    with open('templates/base.html', 'w', encoding='utf-8') as f:
        f.write(base_template)
    
    with open('templates/index.html', 'w', encoding='utf-8') as f:
        f.write(index_template)
    
    with open('templates/article_detail.html', 'w', encoding='utf-8') as f:
        f.write(article_detail_template)
    
    logger.info("Created HTML templates")

# Create CSS styles
def create_styles():
    """Create CSS styles"""
    os.makedirs('static/css', exist_ok=True)
    
    css_content = '''/* Voice News System Styles */

body {
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    line-height: 1.6;
}

.audio-player {
    width: 200px;
    height: 30px;
}

.audio-controls {
    background-color: #f8f9fa;
    padding: 15px;
    border-radius: 5px;
    margin-top: 10px;
}

.card {
    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    transition: box-shadow 0.3s ease;
}

.card:hover {
    box-shadow: 0 4px 8px rgba(0,0,0,0.15);
}

.navbar-brand {
    font-weight: bold;
}

.article-meta {
    font-size: 0.9em;
    border-bottom: 1px solid #dee2e6;
    padding-bottom: 10px;
    margin-bottom: 15px;
}

.btn-sm {
    font-size: 0.8em;
}

.position-sticky {
    top: 20px;
}

/* Dark mode support */
@media (prefers-color-scheme: dark) {
    .card {
        background-color: #2d3748;
        border-color: #4a5568;
    }
    
    .audio-controls {
        background-color: #4a5568;
    }
}

/* Mobile responsive */
@media (max-width: 768px) {
    .audio-player {
        width: 100%;
    }
    
    .container {
        padding-left: 10px;
        padding-right: 10px;
    }
}'''

    with open('static/css/style.css', 'w', encoding='utf-8') as f:
        f.write(css_content)

# Create JavaScript
def create_javascript():
    """Create JavaScript for the web interface"""
    os.makedirs('static/js', exist_ok=True)
    
    js_content = '''// Voice News System JavaScript

// Copy to clipboard function
function copyToClipboard(text) {
    navigator.clipboard.writeText(text).then(function() {
        showAlert('Link copied to clipboard!', 'success');
    }, function(err) {
        showAlert('Failed to copy link', 'error');
    });
}

// Show alert messages
function showAlert(message, type) {
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type === 'error' ? 'danger' : 'success'} alert-dismissible fade show`;
    alertDiv.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    const container = document.querySelector('main .container');
    container.insertBefore(alertDiv, container.firstChild);
    
    // Auto-dismiss after 3 seconds
    setTimeout(() => {
        alertDiv.remove();
    }, 3000);
}

// Audio player enhancements
document.addEventListener('DOMContentLoaded', function() {
    // Add play/pause controls to all audio players
    const audioPlayers = document.querySelectorAll('audio');
    audioPlayers.forEach(player => {
        player.addEventListener('play', function() {
            // Pause other audio players when one starts playing
            audioPlayers.forEach(otherPlayer => {
                if (otherPlayer !== player && !otherPlayer.paused) {
                    otherPlayer.pause();
                }
            });
        });
    });

    // Add loading indicators
    const audioControls = document.querySelectorAll('.audio-controls audio');
    audioControls.forEach(audio => {
        audio.addEventListener('loadstart', function() {
            this.nextElementSibling.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Loading...';
        });
        
        audio.addEventListener('canplay', function() {
            const downloadBtn = this.nextElementSibling;
            if (downloadBtn && downloadBtn.innerHTML.includes('Loading')) {
                downloadBtn.innerHTML = '<i class="fas fa-download"></i>';
            }
        });
    });

    // Auto-refresh article list every 5 minutes
    if (window.location.pathname === '/') {
        setInterval(function() {
            fetch('/api/status')
                .then(response => response.json())
                .then(data => {
                    const statusElement = document.querySelector('.card-body');
                    if (statusElement && data.last_update) {
                        // Update status display without full page reload
                        updateStatusDisplay(data);
                    }
                })
                .catch(error => console.log('Status update failed:', error));
        }, 300000); // 5 minutes
    }
});

// Update status display
function updateStatusDisplay(data) {
    const statusCard = document.querySelector('.card-body');
    if (statusCard) {
        const totalArticles = statusCard.querySelector('p:nth-child(1)');
        const totalAudio = statusCard.querySelector('p:nth-child(2)');
        const lastUpdate = statusCard.querySelector('p:nth-child(3)');
        
        if (totalArticles) totalArticles.innerHTML = `<strong>Total Articles:</strong> ${data.total_articles}`;
        if (totalAudio) totalAudio.innerHTML = `<strong>Audio Files:</strong> ${data.total_audio_files}`;
        if (lastUpdate) lastUpdate.innerHTML = `<strong>Last Update:</strong> ${data.last_update ? data.last_update.slice(0, 19).replace('T', ' ') : 'Never'}`;
    }
}

// Keyboard shortcuts
document.addEventListener('keydown', function(e) {
    // Space to play/pause first audio
    if (e.code === 'Space' && e.target.tagName !== 'INPUT' && e.target.tagName !== 'TEXTAREA') {
        e.preventDefault();
        const firstAudio = document.querySelector('audio');
        if (firstAudio) {
            if (firstAudio.paused) {
                firstAudio.play();
            } else {
                firstAudio.pause();
            }
        }
    }
    
    // Escape to stop all audio
    if (e.code === 'Escape') {
        document.querySelectorAll('audio').forEach(audio => {
            audio.pause();
            audio.currentTime = 0;
        });
    }
});'''

    with open('static/js/app.js', 'w', encoding='utf-8') as f:
        f.write(js_content)

# Test function
def test_web_server():
    """Test the web server with sample data"""
    config = {
        'host': '127.0.0.1',
        'port': 5000,
        'debug': True
    }
    
    # Create templates and assets
    create_templates()
    create_styles()
    create_javascript()
    
    # Create web server
    web_server = NewsWebServer(config)
    
    # Add sample data
    sample_articles = [
        {
            'title': 'AI Breakthrough in Natural Language Processing',
            'url': 'https://example.com/ai-breakthrough',
            'content': 'Researchers have made significant advances in natural language processing...',
            'summary': 'New AI models show remarkable improvements in understanding human language.',
            'description': 'Latest developments in AI and NLP technology.',
            'published_date': datetime.now(),
            'source_domain': 'tech-news.com',
            'word_count': 150,
            'translations': {
                'fr': 'Les nouveaux modèles d\'IA montrent des améliorations remarquables...',
                'es': 'Los nuevos modelos de IA muestran mejoras notables...'
            },
            'audio_files': [
                'output/audio/ai_breakthrough_en_20250819_120000.mp3',
                'output/audio/ai_breakthrough_fr_20250819_120001.mp3'
            ]
        }
    ]
    
    web_server.update_articles(sample_articles)
    
    print("Web server test setup complete!")
    print("Templates, styles, and JavaScript created.")
    print("Run with: web_server.run()")
    
    return web_server

if __name__ == "__main__":
    # Test the web server
    server = test_web_server()
    print("Starting test server...")
    server.run(debug=True)