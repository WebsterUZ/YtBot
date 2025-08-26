#!/usr/bin/env python3
"""
YouTube Downloader Telegram Bot - Main Entry Point
"""

import sys
import os
import logging
from pathlib import Path

# Add the current directory to Python path
sys.path.insert(0, str(Path(__file__).parent))

try:
    from telegram_bot import YouTubeDownloaderBot
    from config import Config
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Please make sure all dependencies are installed:")
    print("pip install -r requirements.txt")
    sys.exit(1)

def setup_logging():
    """Setup logging configuration"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('bot.log'),
            logging.StreamHandler(sys.stdout)
        ]
    )

def check_environment():
    """Check if all required environment variables are set"""
    if not Config.BOT_TOKEN:
        print("❌ BOT_TOKEN not found in environment variables!")
        print("Please create a .env file with your bot token.")
        print("See env_example.txt for reference.")
        return False
    
    print("✅ Environment check passed")
    return True

def check_dependencies():
    """Check if all required dependencies are available"""
    try:
        import yt_dlp
        import telegram
        import dotenv
        print("✅ All dependencies are available")
        return True
    except ImportError as e:
        print(f"❌ Missing dependency: {e}")
        print("Please install dependencies: pip install -r requirements.txt")
        return False

def main():
    """Main entry point"""
    print("🎵 YouTube Downloader Telegram Bot")
    print("=" * 40)
    
    # Setup logging
    setup_logging()
    logger = logging.getLogger(__name__)
    
    # Check environment
    if not check_environment():
        sys.exit(1)
    
    # Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    try:
        # Create and run the bot
        logger.info("Starting YouTube Downloader Bot...")
        bot = YouTubeDownloaderBot()
        bot.run()
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
        print("\n👋 Bot stopped. Goodbye!")
    except Exception as e:
        logger.error(f"Bot crashed: {e}")
        print(f"❌ Bot crashed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main() 