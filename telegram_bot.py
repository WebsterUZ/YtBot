import os
import asyncio
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
from telegram.constants import ParseMode

from config import Config
from youtube_downloader import YouTubeDownloader
from rate_limiter import RateLimiter

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

class YouTubeDownloaderBot:
    def __init__(self):
        self.downloader = YouTubeDownloader()
        self.rate_limiter = RateLimiter()
        self.application = None
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        user = update.effective_user
        welcome_message = f"""
🎵 **Welcome to YouTube Downloader Bot!** 🎵

Hi {user.first_name}! I can help you download YouTube videos and convert them to MP3 or MP4 format.

**How to use:**
1. Send me a YouTube URL
2. Choose your preferred format (MP3/MP4)
3. I'll download and send you the file

**Commands:**
• `/start` - Show this help message
• `/help` - Show detailed help
• `/stats` - Show your download statistics
• `/info <url>` - Get video information without downloading

**Supported formats:**
• 🎵 MP3 (Audio only)
• 🎬 MP4 (Video)

**Note:** Files are limited to 50MB due to Telegram restrictions.

Start by sending me a YouTube URL! 🚀
        """
        
        await update.message.reply_text(
            welcome_message,
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        help_message = """
📖 **Detailed Help Guide**

**How to Download:**
1. Copy a YouTube video URL
2. Send it to this bot
3. Select your preferred format
4. Wait for the download to complete

**Supported URL Formats:**
• `https://www.youtube.com/watch?v=VIDEO_ID`
• `https://youtu.be/VIDEO_ID`
• `https://www.youtube.com/embed/VIDEO_ID`

**Download Limits:**
• Maximum 5 downloads per user every 5 minutes
• File size limit: 50MB
• Admins have unlimited downloads

**Commands:**
• `/start` - Welcome message
• `/help` - This help message
• `/stats` - Your download statistics
• `/info <url>` - Video information
• `/reset` - Reset your download limits (Admin only)

**Troubleshooting:**
• If download fails, try again later
• Check that the URL is valid
• Ensure the video is not private or age-restricted
• For large videos, try MP3 format instead

**Need help?** Contact the bot administrator.
        """
        
        await update.message.reply_text(
            help_message,
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def stats_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /stats command"""
        user_id = update.effective_user.id
        stats = self.rate_limiter.get_user_stats(user_id)
        
        if stats['cooldown_remaining'] > 0:
            minutes = stats['cooldown_remaining'] // 60
            seconds = stats['cooldown_remaining'] % 60
            cooldown_text = f"{minutes}m {seconds}s"
        else:
            cooldown_text = "No cooldown"
        
        stats_message = f"""
📊 **Your Download Statistics**

👤 **User ID:** `{user_id}`
🎯 **Downloads Used:** {stats['downloads_used']}/{Config.MAX_DOWNLOADS_PER_USER}
🔄 **Downloads Remaining:** {stats['downloads_remaining']}
⏰ **Cooldown Remaining:** {cooldown_text}
👑 **Admin Status:** {'Yes' if stats['is_admin'] else 'No'}

**Rate Limit Info:**
• Max downloads: {Config.MAX_DOWNLOADS_PER_USER} per {Config.DOWNLOAD_COOLDOWN // 60} minutes
• File size limit: {Config.MAX_FILE_SIZE // (1024 * 1024)}MB
        """
        
        await update.message.reply_text(
            stats_message,
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def info_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /info command"""
        if not context.args:
            await update.message.reply_text(
                "❌ Please provide a YouTube URL.\nUsage: `/info <youtube_url>`",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        url = context.args[0]
        await update.message.reply_text("⏳ Getting video information...")
        
        try:
            info = self.downloader.get_video_info(url)
            if info:
                duration_min = info['duration'] // 60
                duration_sec = info['duration'] % 60
                
                info_message = f"""
📹 **Video Information**

🎬 **Title:** {info['title']}
👤 **Uploader:** {info['uploader']}
⏱️ **Duration:** {duration_min}:{duration_sec:02d}
👁️ **Views:** {info['view_count']:,}
🔗 **URL:** {info['webpage_url']}

Send the URL again to download!
                """
                
                await update.message.reply_text(
                    info_message,
                    parse_mode=ParseMode.MARKDOWN
                )
            else:
                await update.message.reply_text("❌ Could not get video information. Please check the URL.")
        except Exception as e:
            logger.error(f"Error getting video info: {e}")
            await update.message.reply_text("❌ Error getting video information.")
    
    async def reset_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /reset command (Admin only)"""
        user_id = update.effective_user.id
        
        if not self.rate_limiter.is_admin(user_id):
            await update.message.reply_text("❌ This command is only available to administrators.")
            return
        
        if not context.args:
            await update.message.reply_text(
                "❌ Please provide a user ID.\nUsage: `/reset <user_id>`",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        try:
            target_user_id = int(context.args[0])
            self.rate_limiter.reset_user_limits(target_user_id)
            await update.message.reply_text(f"✅ Reset download limits for user {target_user_id}")
        except ValueError:
            await update.message.reply_text("❌ Invalid user ID. Please provide a valid number.")
    
    async def handle_youtube_url(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle YouTube URL messages"""
        url = update.message.text.strip()
        user_id = update.effective_user.id
        
        # Check if URL is valid
        if not self.downloader.is_valid_youtube_url(url):
            await update.message.reply_text(Config.ERROR_MESSAGES['invalid_url'])
            return
        
        # Check rate limits
        if not self.rate_limiter.is_admin(user_id) and not self.rate_limiter.can_download(user_id):
            cooldown = self.rate_limiter.get_cooldown_remaining(user_id)
            minutes = cooldown // 60
            seconds = cooldown % 60
            
            await update.message.reply_text(
                f"⏳ {Config.ERROR_MESSAGES['rate_limited']}\n"
                f"⏰ Please wait {minutes}m {seconds}s before trying again."
            )
            return
        
        # Get video info
        info = self.downloader.get_video_info(url)
        if not info:
            await update.message.reply_text("❌ Could not get video information. Please check the URL.")
            return
        
        # Store URL in context for callback handling
        context.user_data['pending_url'] = url
        
        # Create format selection keyboard with shorter callback data
        keyboard = [
            [
                InlineKeyboardButton("🎵 MP3 (Audio)", callback_data="dl_mp3"),
                InlineKeyboardButton("🎬 MP4 (Video)", callback_data="dl_mp4")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"📹 **{info['title']}**\n\n"
            f"👤 **Uploader:** {info['uploader']}\n"
            f"⏱️ **Duration:** {info['duration'] // 60}:{info['duration'] % 60:02d}\n\n"
            f"Choose your preferred format:",
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def handle_callback_query(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle callback queries from inline keyboards"""
        query = update.callback_query
        await query.answer()
        
        if query.data.startswith("dl_"):
            format_type = query.data.split("_")[1]  # Get format type (mp3 or mp4)
            url = context.user_data.get('pending_url')
            
            if url:
                await self.process_download(query, url, format_type)
            else:
                await query.edit_message_text("❌ URL not found. Please send the YouTube URL again.")
    
    async def process_download(self, query, url: str, format_type: str):
        """Process the actual download"""
        user_id = query.from_user.id
        
        # Check rate limits again
        if not self.rate_limiter.is_admin(user_id) and not self.rate_limiter.can_download(user_id):
            cooldown = self.rate_limiter.get_cooldown_remaining(user_id)
            minutes = cooldown // 60
            seconds = cooldown % 60
            
            await query.edit_message_text(
                f"⏳ {Config.ERROR_MESSAGES['rate_limited']}\n"
                f"⏰ Please wait {minutes}m {seconds}s before trying again."
            )
            return
        
        # Update message to show processing
        await query.edit_message_text(
            f"⏳ Downloading {format_type.upper()}...\n"
            f"Please wait, this may take a few minutes."
        )
        
        try:
            # Download the file
            success, message, file_path = await self.downloader.download_video(url, format_type)
            
            if success and file_path:
                # Record the download
                self.rate_limiter.record_download(user_id)
                
                # Send the file
                if format_type in ['mp3', 'audio']:
                    await query.message.reply_audio(
                        audio=open(file_path, 'rb'),
                        title=os.path.basename(file_path).replace('.mp3', ''),
                        performer="YouTube Downloader Bot"
                    )
                else:
                    await query.message.reply_video(
                        video=open(file_path, 'rb'),
                        caption=f"📹 Downloaded by YouTube Downloader Bot\nFormat: {format_type.upper()}"
                    )
                
                # Clean up the file
                self.downloader.cleanup_file(file_path)
                
                # Update the original message
                await query.edit_message_text(
                    f"✅ {message}\n"
                    f"📁 Format: {format_type.upper()}\n"
                    f"🎯 Downloads remaining: {self.rate_limiter.get_remaining_downloads(user_id)}"
                )
            else:
                await query.edit_message_text(f"❌ {message}")
                
        except Exception as e:
            logger.error(f"Download error: {e}")
            await query.edit_message_text("❌ An error occurred during download. Please try again.")
    
    async def handle_unknown_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle unknown messages"""
        await update.message.reply_text(
            "🤖 I can only process YouTube URLs and commands.\n\n"
            "Send me a YouTube URL to download, or use /help for more information."
        )

    async def error_handler(self, update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        logger.exception("Unhandled error: %s", context.error)
    
    def run(self):
        """Start the bot"""
        if not Config.BOT_TOKEN:
            logger.error("BOT_TOKEN not found in environment variables!")
            return
        
        # Create application
        self.application = Application.builder().token(Config.BOT_TOKEN).build()
        
        # Add handlers
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("help", self.help_command))
        self.application.add_handler(CommandHandler("stats", self.stats_command))
        self.application.add_handler(CommandHandler("info", self.info_command))
        self.application.add_handler(CommandHandler("reset", self.reset_command))
        
        # Add callback query handler
        self.application.add_handler(CallbackQueryHandler(self.handle_callback_query))
        
        # Add message handler for YouTube URLs
        self.application.add_handler(MessageHandler(
            filters.TEXT & ~filters.COMMAND, 
            self.handle_youtube_url
        ))
        
        # Add handler for unknown messages
        self.application.add_handler(MessageHandler(
            filters.ALL, 
            self.handle_unknown_message
        ))

        # Error handler
        self.application.add_error_handler(self.error_handler)
        
        # Start the bot
        logger.info("Starting YouTube Downloader Bot...")
        self.application.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)

if __name__ == "__main__":
    bot = YouTubeDownloaderBot()
    bot.run() 