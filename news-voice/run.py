# run.py - Simple launcher for the Voice News System
"""
Voice News System Launcher
===========================

A simple script to launch the Voice News System with common configurations.
This provides an easy way to start the system without command-line arguments.

Usage:
    python run.py
"""

import os
import sys
import asyncio
import subprocess
from pathlib import Path

def check_setup():
    """Check if the system is properly set up"""
    required_files = [
        'main.py',
        'modules/newsscraper.py',
        'modules/summarizer.py',
        'modules/translator.py',
        'modules/ttsengine.py',
        'modules/webserver.py',
        'requirements.txt'
    ]
    
    missing_files = []
    for file_path in required_files:
        if not Path(file_path).exists():
            missing_files.append(file_path)
    
    if missing_files:
        print("❌ Missing required files:")
        for file in missing_files:
            print(f"   - {file}")
        print("\nPlease run setup.py first:")
        print("   python setup.py")
        return False
    
    return True

def check_dependencies():
    """Check if required dependencies are installed"""
    try:
        import aiohttp
        import feedparser
        import newspaper
        import transformers
        import googletrans
        import gtts
        import flask
        print("✅ Core dependencies available")
        return True
    except ImportError as e:
        print(f"❌ Missing dependency: {e}")
        print("\nPlease install dependencies:")
        print("   pip install -r requirements.txt")
        return False

def create_config_if_missing():
    """Create default config if missing"""
    config_path = Path('config/config.json')
    
    if not config_path.exists():
        print("📝 Creating default configuration...")
        
        # Ensure config directory exists
        config_path.parent.mkdir(exist_ok=True)
        
        default_config = """{
  "rss_feeds": [
    "http://feeds.bbci.co.uk/news/world/rss.xml",
    "http://rss.cnn.com/rss/edition.rss",
    "https://feeds.npr.org/1001/rss.xml"
  ],
  "summarization": {
    "model_name": "facebook/bart-large-cnn",
    "max_length": 150,
    "min_length": 50,
    "device": "auto"
  },
  "translation": {
    "target_languages": ["hi", "fr", "de", "es"],
    "service": "googletrans"
  },
  "tts": {
    "service": "gtts",
    "output_format": "mp3",
    "speed": 1.0
  },
  "web": {
    "host": "127.0.0.1",
    "port": 5000,
    "debug": true
  },
  "database": {
    "enabled": false
  }
}"""
        
        with open(config_path, 'w') as f:
            f.write(default_config)
        
        print(f"✅ Created default config: {config_path}")

def show_menu():
    """Show interactive menu"""
    print("\n" + "="*50)
    print("🎙️  Voice News System Launcher")
    print("="*50)
    print("\nSelect an option:")
    print("1. 🚀 Start Web Server (recommended)")
    print("2. 📰 Process News Once (generate audio files)")
    print("3. ⏰ Run Scheduled (every hour)")
    print("4. 🔧 System Status Check")
    print("5. 📁 Open Output Directory")
    print("6. ⚙️  Open Configuration")
    print("7. ❌ Exit")
    
    choice = input("\nEnter your choice (1-7): ").strip()
    return choice

def run_web_server():
    """Start the web server"""
    print("\n🚀 Starting web server...")
    print("Access the interface at: http://127.0.0.1:5000")
    print("Press Ctrl+C to stop")
    
    try:
        subprocess.run([sys.executable, "main.py", "--mode=web"])
    except KeyboardInterrupt:
        print("\n✅ Web server stopped")

def process_news_once():
    """Process news articles once"""
    print("\n📰 Processing news articles...")
    print("This will scrape articles, summarize, translate, and generate audio files.")
    
    try:
        subprocess.run([sys.executable, "main.py", "--mode=once"])
        print("\n✅ News processing completed!")
        print("Check the output/audio directory for generated files.")
    except KeyboardInterrupt:
        print("\n⚠️  Processing interrupted")

def run_scheduled():
    """Run on schedule"""
    print("\n⏰ Starting scheduled mode...")
    print("The system will process news every hour.")
    print("Press Ctrl+C to stop")
    
    try:
        subprocess.run([sys.executable, "main.py", "--mode=scheduled", "--interval=60"])
    except KeyboardInterrupt:
        print("\n✅ Scheduled mode stopped")

def system_status():
    """Check system status"""
    print("\n🔧 Checking system status...")
    
    # Check directories
    directories = ['output/audio', 'output/summaries', 'logs', 'config']
    for directory in directories:
        if Path(directory).exists():
            print(f"✅ {directory} - exists")
        else:
            print(f"❌ {directory} - missing")
    
    # Check audio files
    audio_dir = Path('output/audio')
    if audio_dir.exists():
        audio_files = list(audio_dir.glob('*.mp3')) + list(audio_dir.glob('*.wav'))
        print(f"🎵 Audio files: {len(audio_files)}")
    
    # Check summaries
    summary_dir = Path('output/summaries')
    if summary_dir.exists():
        summary_files = list(summary_dir.glob('*.json'))
        print(f"📄 Summary files: {len(summary_files)}")
    
    # Check logs
    log_dir = Path('logs')
    if log_dir.exists():
        log_files = list(log_dir.glob('*.log'))
        print(f"📋 Log files: {len(log_files)}")
    
    print("\n✅ System status check completed")

def open_output_directory():
    """Open output directory in file explorer"""
    output_dir = Path('output')
    
    if not output_dir.exists():
        print("❌ Output directory doesn't exist yet")
        print("Run the system once to create output files")
        return
    
    try:
        if sys.platform == "win32":
            os.startfile(output_dir)
        elif sys.platform == "darwin":  # macOS
            subprocess.run(["open", output_dir])
        else:  # Linux
            subprocess.run(["xdg-open", output_dir])
        
        print(f"📁 Opened {output_dir.absolute()}")
    except Exception as e:
        print(f"❌ Could not open directory: {e}")
        print(f"Manual path: {output_dir.absolute()}")

def open_configuration():
    """Open configuration file"""
    config_file = Path('config/config.json')
    
    if not config_file.exists():
        create_config_if_missing()
    
    try:
        if sys.platform == "win32":
            os.startfile(config_file)
        elif sys.platform == "darwin":  # macOS
            subprocess.run(["open", config_file])
        else:  # Linux
            subprocess.run(["xdg-open", config_file])
        
        print(f"⚙️  Opened {config_file.absolute()}")
    except Exception as e:
        print(f"❌ Could not open config file: {e}")
        print(f"Manual path: {config_file.absolute()}")

def main():
    """Main launcher function"""
    print("Voice-Based Multilingual News Summarization and Delivery")
    print("Launcher Script v1.0")
    
    # Check if system is set up
    if not check_setup():
        return
    
    # Check dependencies
    if not check_dependencies():
        return
    
    # Create config if missing
    create_config_if_missing()
    
    # Ensure directories exist
    directories = ['output/audio', 'output/summaries', 'logs']
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
    
    # Main menu loop
    while True:
        choice = show_menu()
        
        if choice == '1':
            run_web_server()
        elif choice == '2':
            process_news_once()
        elif choice == '3':
            run_scheduled()
        elif choice == '4':
            system_status()
        elif choice == '5':
            open_output_directory()
        elif choice == '6':
            open_configuration()
        elif choice == '7':
            print("\n👋 Goodbye!")
            break
        else:
            print("❌ Invalid choice. Please select 1-7.")
        
        # Wait for user before showing menu again
        if choice in ['1', '2', '3']:
            input("\nPress Enter to continue...")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!")
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        input("Press Enter to exit...")