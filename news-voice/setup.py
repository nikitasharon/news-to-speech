# setup.py - Setup Script for Voice News System
"""
Voice-Based Multilingual News Summarization and Delivery System
Setup and Installation Script

This script sets up the project environment, installs dependencies,
and creates necessary directories and configuration files.

Usage:
    python setup.py
"""

import os
import sys
import subprocess
import json
import shutil
from pathlib import Path

def create_project_structure():
    """Create the project directory structure"""
    print("Creating project directory structure...")
    
    directories = [
        "modules",
        "config", 
        "output/audio",
        "output/summaries",
        "cache/translations",
        "logs",
        "static/css",
        "static/js", 
        "static/images",
        "templates",
        "tests"
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
        print(f"  ✓ Created {directory}")

def install_dependencies():
    """Install Python dependencies"""
    print("\nInstalling Python dependencies...")
    print("This may take a few minutes...")
    
    try:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "-r", "requirements.txt"
        ])
        print("  ✓ Dependencies installed successfully")
    except subprocess.CalledProcessError as e:
        print(f"  ✗ Error installing dependencies: {e}")
        return False
    
    return True

def download_nltk_data():
    """Download required NLTK data"""
    print("\nDownloading NLTK data...")
    
    try:
        import nltk
        nltk.download('punkt', quiet=True)
        nltk.download('stopwords', quiet=True)
        print("  ✓ NLTK data downloaded")
    except ImportError:
        print("  ! NLTK not available, skipping data download")
    except Exception as e:
        print(f"  ! Error downloading NLTK data: {e}")

def create_config_file():
    """Create default configuration file if it doesn't exist"""
    print("\nCreating configuration file...")
    
    config_path = "config/config.json"
    
    if os.path.exists(config_path):
        print(f"  ! Configuration file already exists: {config_path}")
        return
    
    # Default configuration
    default_config = {
        "rss_feeds": [
            "http://feeds.bbci.co.uk/news/world/rss.xml",
            "http://rss.cnn.com/rss/edition.rss",
            "https://feeds.npr.org/1001/rss.xml",
            "https://feeds.reuters.com/reuters/topNews"
        ],
        "summarization": {
            "model_name": "facebook/bart-large-cnn",
            "max_length": 150,
            "min_length": 50,
            "device": "auto"
        },
        "translation": {
            "target_languages": ["hi", "fr", "de", "es"],
            "service": "googletrans",
            "cache_dir": "cache/translations"
        },
        "tts": {
            "service": "gtts",
            "output_format": "mp3",
            "output_dir": "output/audio",
            "speed": 1.0
        },
        "web": {
            "host": "127.0.0.1",
            "port": 5000,
            "debug": True,
            "secret_key": "change-this-secret-key-in-production"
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
    
    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(default_config, f, indent=2)
        print(f"  ✓ Created configuration file: {config_path}")
    except Exception as e:
        print(f"  ✗ Error creating configuration file: {e}")

def create_env_file():
    """Create environment file template"""
    print("\nCreating environment file template...")
    
    env_content = """# Voice News System Environment Variables
# Copy this file to .env and fill in your API keys

# Optional: OpenAI API Key (if using GPT models)
# OPENAI_API_KEY=your_openai_api_key_here

# Optional: ElevenLabs API Key (for premium TTS)
# ELEVENLABS_API_KEY=your_elevenlabs_api_key_here

# Optional: NewsAPI Key (for more news sources)
# NEWS_API_KEY=your_newsapi_key_here

# Database Configuration (if using PostgreSQL)
# DATABASE_URL=postgresql://username:password@localhost:5432/voice_news

# Web Configuration
# FLASK_SECRET_KEY=your_secret_key_here

# Development Settings
# DEBUG=True
# LOG_LEVEL=INFO
"""
    
    try:
        with open('.env.template', 'w') as f:
            f.write(env_content)
        print("  ✓ Created .env.template file")
        print("    Copy .env.template to .env and add your API keys if needed")
    except Exception as e:
        print(f"  ✗ Error creating .env template: {e}")

def create_launch_scripts():
    """Create convenient launch scripts"""
    print("\nCreating launch scripts...")
    
    # Windows batch script
    windows_script = """@echo off
echo Starting Voice News System...
python main.py --mode=web
pause
"""
    
    # Linux/Mac shell script
    unix_script = """#!/bin/bash
echo "Starting Voice News System..."
python3 main.py --mode=web
"""
    
    try:
        # Windows launcher
        with open('start_voice_news.bat', 'w') as f:
            f.write(windows_script)
        
        # Unix launcher
        with open('start_voice_news.sh', 'w') as f:
            f.write(unix_script)
        
        # Make shell script executable on Unix systems
        if os.name != 'nt':  # Not Windows
            os.chmod('start_voice_news.sh', 0o755)
        
        print("  ✓ Created launch scripts")
        print("    Windows: start_voice_news.bat")
        print("    Linux/Mac: start_voice_news.sh")
        
    except Exception as e:
        print(f"  ✗ Error creating launch scripts: {e}")

def create_html_templates():
    """Create basic HTML templates"""
    print("\nCreating HTML templates...")
    
    # Import web server module to create templates
    try:
        sys.path.append('modules')
        from web_server import create_templates, create_styles, create_javascript
        
        create_templates()
        create_styles()
        create_javascript()
        
        print("  ✓ Created HTML templates, CSS, and JavaScript files")
    except Exception as e:
        print(f"  ! Could not create templates: {e}")
        print("    Templates will be created when the web server starts")

def check_system_requirements():
    """Check if system requirements are met"""
    print("\nChecking system requirements...")
    
    # Check Python version
    python_version = sys.version_info
    if python_version < (3, 8):
        print(f"  ✗ Python 3.8+ required, found {python_version.major}.{python_version.minor}")
        return False
    else:
        print(f"  ✓ Python {python_version.major}.{python_version.minor}.{python_version.micro}")
    
    # Check pip
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "--version"], 
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("  ✓ pip is available")
    except subprocess.CalledProcessError:
        print("  ✗ pip is not available")
        return False
    
    return True

def print_next_steps():
    """Print instructions for next steps"""
    print("\n" + "="*60)
    print("🎉 SETUP COMPLETE!")
    print("="*60)
    print("\nNext steps:")
    print("\n1. Activate your virtual environment (if using one):")
    print("   python -m venv venv")
    print("   # Windows: venv\\Scripts\\activate")
    print("   # Linux/Mac: source venv/bin/activate")
    
    print("\n2. Run the system:")
    print("   # Run once and generate audio:")
    print("   python main.py --mode=once")
    print()
    print("   # Start web server:")
    print("   python main.py --mode=web")
    print()
    print("   # Run on schedule (every hour):")
    print("   python main.py --mode=scheduled --interval=60")
    
    print("\n3. Access the web interface:")
    print("   Open your browser and go to: http://127.0.0.1:5000")
    
    print("\n4. Optional configuration:")
    print("   - Edit config/config.json to customize settings")
    print("   - Copy .env.template to .env and add API keys")
    print("   - Enable database by setting 'enabled': true in config")
    
    print("\n5. For VS Code development:")
    print("   - Open this folder in VS Code")
    print("   - Install Python extension")
    print("   - Select your Python interpreter")
    print("   - Use integrated terminal to run commands")
    
    print("\nTroubleshooting:")
    print("   - Check logs/ directory for error logs")
    print("   - Ensure all dependencies are installed")
    print("   - Check internet connection for RSS feeds")
    
    print("\n" + "="*60)

def main():
    """Main setup function"""
    print("Voice-Based Multilingual News Summarization and Delivery")
    print("Setup Script")
    print("="*60)
    
    # Check system requirements
    if not check_system_requirements():
        print("\n❌ System requirements not met. Please install Python 3.8+ and pip.")
        return False
    
    # Create project structure
    create_project_structure()
    
    # Install dependencies
    if not install_dependencies():
        print("\n❌ Failed to install dependencies. Please check your internet connection and try again.")
        return False
    
    # Download NLTK data
    download_nltk_data()
    
    # Create configuration files
    create_config_file()
    create_env_file()
    
    # Create launch scripts
    create_launch_scripts()
    
    # Create HTML templates
    create_html_templates()
    
    # Print next steps
    print_next_steps()
    
    return True

if __name__ == "__main__":
    try:
        success = main()
        if success:
            print("\n✅ Setup completed successfully!")
        else:
            print("\n❌ Setup failed. Please check the errors above.")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n\n❌ Setup interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error during setup: {e}")
        sys.exit(1)