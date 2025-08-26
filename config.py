import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class Config:
    # Telegram Bot Token
    BOT_TOKEN = os.getenv('BOT_TOKEN')
    
    # Admin user IDs (comma-separated)
    ADMIN_IDS = [int(id.strip()) for id in os.getenv('ADMIN_IDS', '').split(',') if id.strip()]
    
    # Download settings
    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB (Telegram limit for bots)
    DOWNLOAD_PATH = os.getenv('DOWNLOAD_PATH', './downloads')
    
    # Video quality preferences
    VIDEO_QUALITY = os.getenv('VIDEO_QUALITY', 'best')
    AUDIO_QUALITY = os.getenv('AUDIO_QUALITY', 'best')
    
    # Rate limiting
    MAX_DOWNLOADS_PER_USER = int(os.getenv('MAX_DOWNLOADS_PER_USER', '5'))
    DOWNLOAD_COOLDOWN = int(os.getenv('DOWNLOAD_COOLDOWN', '300'))  # 5 minutes
    
    # Supported formats
    SUPPORTED_FORMATS = {
        'mp3': 'audio',
        'mp4': 'video',
        'audio': 'audio',
        'video': 'video'
    }
    
    # Error messages
    ERROR_MESSAGES = {
        'invalid_url': '❌ Invalid YouTube URL. Please provide a valid YouTube video link.',
        'download_failed': '❌ Download failed. Please try again later.',
        'file_too_large': '❌ File is too large for Telegram (max 50MB).',
        'rate_limited': '⏳ You\'ve reached the download limit. Please wait before trying again.',
        'unsupported_format': '❌ Unsupported format. Use: mp3, mp4, audio, or video.',
        'processing': '⏳ Processing your request...',
        'success': '✅ Download completed successfully!'
    } 