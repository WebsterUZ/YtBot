import time
from typing import Dict, List
from config import Config

class RateLimiter:
    def __init__(self):
        self.user_downloads: Dict[int, List[float]] = {}
    
    def can_download(self, user_id: int) -> bool:
        """
        Check if user can download based on rate limits
        
        Args:
            user_id: Telegram user ID
            
        Returns:
            True if user can download, False otherwise
        """
        current_time = time.time()
        
        # Initialize user downloads if not exists
        if user_id not in self.user_downloads:
            self.user_downloads[user_id] = []
        
        # Remove old downloads outside the cooldown window
        self.user_downloads[user_id] = [
            download_time for download_time in self.user_downloads[user_id]
            if current_time - download_time < Config.DOWNLOAD_COOLDOWN
        ]
        
        # Check if user has exceeded download limit
        if len(self.user_downloads[user_id]) >= Config.MAX_DOWNLOADS_PER_USER:
            return False
        
        return True
    
    def record_download(self, user_id: int):
        """
        Record a download for the user
        
        Args:
            user_id: Telegram user ID
        """
        current_time = time.time()
        
        if user_id not in self.user_downloads:
            self.user_downloads[user_id] = []
        
        self.user_downloads[user_id].append(current_time)
    
    def get_remaining_downloads(self, user_id: int) -> int:
        """
        Get remaining downloads for user
        
        Args:
            user_id: Telegram user ID
            
        Returns:
            Number of remaining downloads
        """
        current_time = time.time()
        
        if user_id not in self.user_downloads:
            return Config.MAX_DOWNLOADS_PER_USER
        
        # Remove old downloads
        self.user_downloads[user_id] = [
            download_time for download_time in self.user_downloads[user_id]
            if current_time - download_time < Config.DOWNLOAD_COOLDOWN
        ]
        
        return max(0, Config.MAX_DOWNLOADS_PER_USER - len(self.user_downloads[user_id]))
    
    def get_cooldown_remaining(self, user_id: int) -> int:
        """
        Get remaining cooldown time for user
        
        Args:
            user_id: Telegram user ID
            
        Returns:
            Remaining cooldown time in seconds
        """
        current_time = time.time()
        
        if user_id not in self.user_downloads:
            return 0
        
        # Get the oldest download time
        if self.user_downloads[user_id]:
            oldest_download = min(self.user_downloads[user_id])
            cooldown_remaining = Config.DOWNLOAD_COOLDOWN - (current_time - oldest_download)
            return max(0, int(cooldown_remaining))
        
        return 0
    
    def is_admin(self, user_id: int) -> bool:
        """
        Check if user is admin (admins bypass rate limits)
        
        Args:
            user_id: Telegram user ID
            
        Returns:
            True if user is admin
        """
        return user_id in Config.ADMIN_IDS
    
    def reset_user_limits(self, user_id: int):
        """
        Reset rate limits for a user (admin function)
        
        Args:
            user_id: Telegram user ID
        """
        if user_id in self.user_downloads:
            self.user_downloads[user_id] = []
    
    def get_user_stats(self, user_id: int) -> Dict:
        """
        Get user download statistics
        
        Args:
            user_id: Telegram user ID
            
        Returns:
            Dictionary with user stats
        """
        current_time = time.time()
        
        if user_id not in self.user_downloads:
            return {
                'downloads_used': 0,
                'downloads_remaining': Config.MAX_DOWNLOADS_PER_USER,
                'cooldown_remaining': 0,
                'is_admin': self.is_admin(user_id)
            }
        
        # Remove old downloads
        self.user_downloads[user_id] = [
            download_time for download_time in self.user_downloads[user_id]
            if current_time - download_time < Config.DOWNLOAD_COOLDOWN
        ]
        
        downloads_used = len(self.user_downloads[user_id])
        downloads_remaining = max(0, Config.MAX_DOWNLOADS_PER_USER - downloads_used)
        cooldown_remaining = self.get_cooldown_remaining(user_id)
        
        return {
            'downloads_used': downloads_used,
            'downloads_remaining': downloads_remaining,
            'cooldown_remaining': cooldown_remaining,
            'is_admin': self.is_admin(user_id)
        } 