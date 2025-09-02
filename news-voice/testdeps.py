# test_deps.py - Test Dependencies Installation
"""
Simple script to test if all required dependencies are properly installed.
Run this before running the main application.
"""

import sys
import importlib

def test_import(module_name, package=None):
    """Test if a module can be imported"""
    try:
        if package:
            module = importlib.import_module(f"{package}.{module_name}")
        else:
            module = importlib.import_module(module_name)
        return True, f"✅ {module_name} - OK"
    except ImportError as e:
        return False, f"❌ {module_name} - FAILED: {e}"
    except Exception as e:
        return False, f"⚠️  {module_name} - ERROR: {e}"

def main():
    """Test all required dependencies"""
    print("Testing Voice News System Dependencies")
    print("=" * 50)
    
    # Core Python modules (should always work)
    core_modules = [
        "os", "sys", "json", "logging", "datetime", 
        "asyncio", "threading", "hashlib", "argparse"
    ]
    
    print("\n📦 Core Python Modules:")
    all_core_ok = True
    for module in core_modules:
        success, message = test_import(module)
        print(f"  {message}")
        if not success:
            all_core_ok = False
    
    # Required third-party packages
    required_packages = [
        "aiohttp",
        "feedparser", 
        "newspaper",
        "requests",
        "torch",
        "transformers",
        "nltk",
        "googletrans",
        "gtts",
        "flask"
    ]
    
    print("\n📦 Required Third-Party Packages:")
    all_required_ok = True
    for package in required_packages:
        success, message = test_import(package)
        print(f"  {message}")
        if not success:
            all_required_ok = False
    
    # Optional packages
    optional_packages = [
        "pydub",
        "sqlalchemy", 
        "python_dotenv",
        "tqdm"
    ]
    
    print("\n📦 Optional Packages:")
    for package in optional_packages:
        success, message = test_import(package)
        print(f"  {message}")
    
    # Test specific imports that were failing
    print("\n📦 Specific Functionality Tests:")
    
    # Test newspaper3k
    try:
        from newspaper import Article
        print("  ✅ newspaper.Article - OK")
    except Exception as e:
        print(f"  ❌ newspaper.Article - FAILED: {e}")
    
    # Test transformers
    try:
        from transformers import pipeline
        print("  ✅ transformers.pipeline - OK")
    except Exception as e:
        print(f"  ❌ transformers.pipeline - FAILED: {e}")
    
    # Test Flask
    try:
        from flask import Flask, render_template
        print("  ✅ Flask imports - OK")
    except Exception as e:
        print(f"  ❌ Flask imports - FAILED: {e}")
    
    # Summary
    print("\n" + "=" * 50)
    if all_core_ok and all_required_ok:
        print("🎉 All required dependencies are installed!")
        print("You can now run the Voice News System.")
        print("\nNext steps:")
        print("1. python run.py")
        print("2. Select option 1 (Start Web Server)")
        print("3. Open http://127.0.0.1:5000 in your browser")
    else:
        print("❌ Some dependencies are missing.")
        print("\nTo fix:")
        print("1. Make sure virtual environment is activated")
        print("2. Run: pip install -r requirements.txt")
        print("3. Or install packages manually as shown above")
    
    print("=" * 50)

if __name__ == "__main__":
    main()