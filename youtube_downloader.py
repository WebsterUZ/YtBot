import os
import re
import yt_dlp
import asyncio
from typing import Dict, Optional, Tuple
from config import Config

class YouTubeDownloader:
    def __init__(self):
        self.download_path = Config.DOWNLOAD_PATH
        self.ensure_download_directory()
    
    def ensure_download_directory(self):
        """Create download directory if it doesn't exist"""
        if not os.path.exists(self.download_path):
            os.makedirs(self.download_path)
    
    def is_valid_youtube_url(self, url: str) -> bool:
        """Check if the URL is a valid YouTube URL"""
        youtube_patterns = [
            r'(?:https?://)?(?:www\.)?youtube\.com/watch\?v=[\w-]+',
            r'(?:https?://)?(?:www\.)?youtu\.be/[\w-]+',
            r'(?:https?://)?(?:www\.)?youtube\.com/embed/[\w-]+',
            r'(?:https?://)?(?:www\.)?youtube\.com/v/[\w-]+',
            r'(?:https?://)?(?:www\.)?youtube\.com/shorts/[\w-]+(?:\?[^?]*)?'
        ]
        
        for pattern in youtube_patterns:
            if re.match(pattern, url):
                return True
        return False
    
    def normalize_youtube_url(self, url: str) -> str:
        """Normalize various YouTube URL forms to a clean watch URL with only video id."""
        # Try watch?v=
        match = re.search(r'[?&]v=([\w-]{6,})', url)
        if match:
            video_id = match.group(1)
            return f'https://www.youtube.com/watch?v={video_id}'
        # shorts
        if '/shorts/' in url:
            try:
                video_id = url.split('/shorts/')[1].split('?')[0].split('&')[0]
                return f'https://www.youtube.com/watch?v={video_id}'
            except Exception:
                pass
        # youtu.be
        match2 = re.search(r'youtu\.be/([\w-]{6,})', url)
        if match2:
            return f'https://www.youtube.com/watch?v={match2.group(1)}'
        return url
    
    def get_video_info(self, url: str) -> Optional[Dict]:
        """Get video information without downloading"""
        try:
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': True,
                # Add headers to avoid 403 errors
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                    'Accept-Language': 'en-us,en;q=0.5',
                    'Sec-Fetch-Mode': 'navigate',
                },
                # Retry options
                'retries': 3,
                'fragment_retries': 3,
                'skip_unavailable_fragments': True,
                'noplaylist': True,
                'geo_bypass': True,
                'source_address': '0.0.0.0',
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                return {
                    'title': info.get('title', 'Unknown'),
                    'duration': info.get('duration', 0),
                    'uploader': info.get('uploader', 'Unknown'),
                    'view_count': info.get('view_count', 0),
                    'thumbnail': info.get('thumbnail', ''),
                    'webpage_url': info.get('webpage_url', url)
                }
        except Exception as e:
            print(f"Error getting video info: {e}")
            return None
    
    async def download_video(self, url: str, format_type: str = 'mp4', quality: str = 'best') -> Tuple[bool, str, Optional[str]]:
        """
        Download YouTube video/audio
        
        Args:
            url: YouTube URL
            format_type: 'mp3', 'mp4', 'audio', 'video'
            quality: Quality preference
            
        Returns:
            Tuple of (success, message, file_path)
        """
        if not self.is_valid_youtube_url(url):
            return False, Config.ERROR_MESSAGES['invalid_url'], None
        
        # Normalize URL (strip playlist and keep only video id)
        normalized_url = self.normalize_youtube_url(url)
        
        # Try different URL formats
        urls_to_try = []
        if normalized_url != url:
            urls_to_try.append(normalized_url)
        urls_to_try.append(url)
        
        if '/shorts/' in url:
            # Add standard watch URL from shorts
            video_id = url.split('/shorts/')[1].split('?')[0]
            urls_to_try.insert(0, f'https://www.youtube.com/watch?v={video_id}')
        
        for try_url in urls_to_try:
            print(f"Attempting download with URL: {try_url}")
            
            # Try primary download method
            try:
                # Configure yt-dlp options based on format
                if format_type in ['mp3', 'audio']:
                    ydl_opts = self._get_audio_options(quality)
                else:
                    ydl_opts = self._get_video_options(quality)
                
                # Download the file
                file_path = await self._download_with_ydl(try_url, ydl_opts)
                
                if file_path and os.path.exists(file_path):
                    file_size = os.path.getsize(file_path)
                    
                    # Check file size limit
                    if file_size > Config.MAX_FILE_SIZE:
                        os.remove(file_path)
                        continue  # Try next URL
                    
                    return True, Config.ERROR_MESSAGES['success'], file_path
                else:
                    continue  # Try next URL
                    
            except Exception as e:
                print(f"Primary download error with {try_url}: {e}")
                
                # Try fallback method with different options
                try:
                    print("Trying fallback download method...")
                    fallback_opts = self._get_fallback_options(format_type, quality)
                    file_path = await self._download_with_ydl(try_url, fallback_opts)
                    
                    if file_path and os.path.exists(file_path):
                        file_size = os.path.getsize(file_path)
                        
                        # Check file size limit
                        if file_size > Config.MAX_FILE_SIZE:
                            os.remove(file_path)
                            continue  # Try next URL
                        
                        return True, Config.ERROR_MESSAGES['success'], file_path
                    else:
                        continue  # Try next URL
                        
                except Exception as fallback_e:
                    print(f"Fallback download error with {try_url}: {fallback_e}")
                    
                    # Try third fallback method with ultra-aggressive options
                    try:
                        print("Trying ultra-aggressive fallback method...")
                        ultra_opts = self._get_ultra_fallback_options(format_type, quality)
                        file_path = await self._download_with_ydl(try_url, ultra_opts)
                        
                        if file_path and os.path.exists(file_path):
                            file_size = os.path.getsize(file_path)
                            
                            # Check file size limit
                            if file_size > Config.MAX_FILE_SIZE:
                                os.remove(file_path)
                                continue  # Try next URL
                            
                            return True, Config.ERROR_MESSAGES['success'], file_path
                        else:
                            continue  # Try next URL
                            
                    except Exception as ultra_e:
                        print(f"Ultra-aggressive fallback error with {try_url}: {ultra_e}")
                        
                        # Try nuclear-level fallback method
                        try:
                            print("Trying nuclear-level fallback method...")
                            nuclear_opts = self._get_nuclear_fallback_options(format_type, quality)
                            file_path = await self._download_with_ydl(try_url, nuclear_opts)
                            
                            if file_path and os.path.exists(file_path):
                                file_size = os.path.getsize(file_path)
                                
                                # Check file size limit
                                if file_size > Config.MAX_FILE_SIZE:
                                    os.remove(file_path)
                                    continue  # Try next URL
                                
                                return True, Config.ERROR_MESSAGES['success'], file_path
                            else:
                                continue  # Try next URL
                                
                        except Exception as nuclear_e:
                            print(f"Nuclear-level fallback error with {try_url}: {nuclear_e}")
                            
                            # Try quantum-level fallback method
                            try:
                                print("Trying quantum-level fallback method...")
                                quantum_opts = self._get_quantum_fallback_options(format_type, quality)
                                file_path = await self._download_with_ydl(try_url, quantum_opts)
                                
                                if file_path and os.path.exists(file_path):
                                    file_size = os.path.getsize(file_path)
                                    
                                    # Check file size limit
                                    if file_size > Config.MAX_FILE_SIZE:
                                        os.remove(file_path)
                                        continue  # Try next URL
                                    
                                    return True, Config.ERROR_MESSAGES['success'], file_path
                                else:
                                    continue  # Try next URL
                                    
                            except Exception as quantum_e:
                                print(f"Quantum-level fallback error with {try_url}: {quantum_e}")
                                continue  # Try next URL
    
        # If all URLs and methods failed
        return False, Config.ERROR_MESSAGES['download_failed'], None
    
    def _get_audio_options(self, quality: str) -> Dict:
        """Get yt-dlp options for audio download"""
        return {
            'format': 'bestaudio/best',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
            'outtmpl': os.path.join(self.download_path, '%(title)s.%(ext)s'),
            'quiet': True,
            'no_warnings': True,
            'extractaudio': True,
            'audioformat': 'mp3',
            'audioquality': '0',
            # Add headers to avoid 403 errors
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-us,en;q=0.5',
                'Sec-Fetch-Mode': 'navigate',
            },
            # Retry options
            'retries': 3,
            'fragment_retries': 3,
            'skip_unavailable_fragments': True,
            # Cookie handling
            'cookiesfrombrowser': None,
            'noplaylist': True,
            'geo_bypass': True,
            'source_address': '0.0.0.0',
        }
    
    def _get_video_options(self, quality: str) -> Dict:
        """Get yt-dlp options for video download"""
        return {
            'format': f'best[filesize<{Config.MAX_FILE_SIZE}]/best',
            'outtmpl': os.path.join(self.download_path, '%(title)s.%(ext)s'),
            'quiet': True,
            'no_warnings': True,
            'merge_output_format': 'mp4',
            # Add headers to avoid 403 errors
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-us,en;q=0.5',
                'Sec-Fetch-Mode': 'navigate',
            },
            # Retry options
            'retries': 3,
            'fragment_retries': 3,
            'skip_unavailable_fragments': True,
            # Cookie handling
            'cookiesfrombrowser': None,
            'noplaylist': True,
            'geo_bypass': True,
            'source_address': '0.0.0.0',
        }
    
    async def _download_with_ydl(self, url: str, ydl_opts: Dict) -> Optional[str]:
        """Download file using yt-dlp in async context"""
        def download():
            try:
                # Ensure robust network defaults across all calls
                opts = dict(ydl_opts)
                opts.setdefault('socket_timeout', 120)
                opts.setdefault('http_chunk_size', 10 * 1024 * 1024)  # 10MB chunks
                opts.setdefault('concurrent_fragments', 1)
                opts.setdefault('retries', 5)
                opts.setdefault('fragment_retries', 5)
                
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                    # Get the downloaded file path
                    if 'requested_downloads' in info:
                        return info['requested_downloads'][0]['filepath']
                    return None
            except Exception as e:
                print(f"yt-dlp error: {e}")
                return None
        
        # Run yt-dlp in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        file_path = await loop.run_in_executor(None, download)
        return file_path
    
    def _get_fallback_options(self, format_type: str, quality: str) -> Dict:
        """Get fallback yt-dlp options for when primary method fails"""
        if format_type in ['mp3', 'audio']:
            return {
                'format': 'worstaudio/worst',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '128',
                }],
                'outtmpl': os.path.join(self.download_path, '%(title)s.%(ext)s'),
                'quiet': True,
                'no_warnings': True,
                'extractaudio': True,
                'audioformat': 'mp3',
                'audioquality': '0',
                # Aggressive headers for fallback
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'DNT': '1',
                    'Connection': 'keep-alive',
                    'Upgrade-Insecure-Requests': '1',
                },
                'retries': 10,
                'fragment_retries': 10,
                'skip_unavailable_fragments': True,
                'ignoreerrors': True,
                'no_check_certificate': True,
                'prefer_insecure': True,
                'noplaylist': True,
                'geo_bypass': True,
                'source_address': '0.0.0.0',
            }
        else:
            return {
                'format': 'worst[filesize<{Config.MAX_FILE_SIZE}]/worst',
                'outtmpl': os.path.join(self.download_path, '%(title)s.%(ext)s'),
                'quiet': True,
                'no_warnings': True,
                'merge_output_format': 'mp4',
                # Aggressive headers for fallback
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'DNT': '1',
                    'Connection': 'keep-alive',
                    'Upgrade-Insecure-Requests': '1',
                },
                'retries': 10,
                'fragment_retries': 10,
                'skip_unavailable_fragments': True,
                'ignoreerrors': True,
                'no_check_certificate': True,
                'prefer_insecure': True,
                'noplaylist': True,
                'geo_bypass': True,
                'source_address': '0.0.0.0',
            }
    
    def _get_ultra_fallback_options(self, format_type: str, quality: str) -> Dict:
        """Get ultra-aggressive yt-dlp options for when all other methods fail"""
        if format_type in ['mp3', 'audio']:
            return {
                'format': 'worstaudio/worst',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '96',
                }],
                'outtmpl': os.path.join(self.download_path, '%(title)s.%(ext)s'),
                'quiet': True,
                'no_warnings': True,
                'extractaudio': True,
                'audioformat': 'mp3',
                'audioquality': '0',
                # Nuclear-level headers
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_1_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1.2 Mobile/15E148 Safari/604.1',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'DNT': '1',
                    'Connection': 'keep-alive',
                    'Upgrade-Insecure-Requests': '1',
                    'Sec-Fetch-Dest': 'document',
                    'Sec-Fetch-Mode': 'navigate',
                    'Sec-Fetch-Site': 'none',
                    'Sec-Fetch-User': '?1',
                    'Cache-Control': 'no-cache',
                    'Pragma': 'no-cache',
                    'X-Requested-With': 'XMLHttpRequest',
                    'Referer': 'https://www.youtube.com/',
                    'Origin': 'https://www.youtube.com',
                },
                'retries': 20,
                'fragment_retries': 20,
                'skip_unavailable_fragments': True,
                'ignoreerrors': True,
                'no_check_certificate': True,
                'prefer_insecure': True,
                'sleep_interval': 2,
                'max_sleep_interval': 10,
                'sleep_interval_requests': 2,
                'max_sleep_interval_requests': 10,
                'extractor_args': {
                    'youtube': {
                        'player_client': ['android'],
                        'player_skip': ['webpage', 'configs'],
                    }
                },
                'noplaylist': True,
                'geo_bypass': True,
                'source_address': '0.0.0.0',
            }
        else:
            return {
                'format': 'worst[filesize<{Config.MAX_FILE_SIZE}]/worst',
                'outtmpl': os.path.join(self.download_path, '%(title)s.%(ext)s'),
                'quiet': True,
                'no_warnings': True,
                'merge_output_format': 'mp4',
                # Nuclear-level headers
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_1_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1.2 Mobile/15E148 Safari/604.1',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'DNT': '1',
                    'Connection': 'keep-alive',
                    'Upgrade-Insecure-Requests': '1',
                    'Sec-Fetch-Dest': 'document',
                    'Sec-Fetch-Mode': 'navigate',
                    'Sec-Fetch-Site': 'none',
                    'Sec-Fetch-User': '?1',
                    'Cache-Control': 'no-cache',
                    'Pragma': 'no-cache',
                    'X-Requested-With': 'XMLHttpRequest',
                    'Referer': 'https://www.youtube.com/',
                    'Origin': 'https://www.youtube.com',
                },
                'retries': 20,
                'fragment_retries': 20,
                'skip_unavailable_fragments': True,
                'ignoreerrors': True,
                'no_check_certificate': True,
                'prefer_insecure': True,
                'sleep_interval': 2,
                'max_sleep_interval': 10,
                'sleep_interval_requests': 2,
                'max_sleep_interval_requests': 10,
                'extractor_args': {
                    'youtube': {
                        'player_client': ['android'],
                        'player_skip': ['webpage', 'configs'],
                    }
                },
                'noplaylist': True,
                'geo_bypass': True,
                'source_address': '0.0.0.0',
            }
    
    def _get_nuclear_fallback_options(self, format_type: str, quality: str) -> Dict:
        """Get nuclear-level yt-dlp options for when all other methods fail"""
        if format_type in ['mp3', 'audio']:
            return {
                'format': 'worstaudio/worst',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '64',
                }],
                'outtmpl': os.path.join(self.download_path, '%(title)s.%(ext)s'),
                'quiet': True,
                'no_warnings': True,
                'extractaudio': True,
                'audioformat': 'mp3',
                'audioquality': '0',
                # Ultimate-level headers - iOS YouTube app
                'http_headers': {
                    'User-Agent': 'com.google.ios.youtube/18.11.1 (iPhone; iOS 17.1.2; Scale/3.00)',
                    'Accept': '*/*',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'Connection': 'keep-alive',
                    'X-YouTube-Client-Name': '2',
                    'X-YouTube-Client-Version': '2.20231219.05.00',
                    'X-YouTube-Device': 'iPhone',
                    'X-YouTube-Platform': 'iOS',
                },
                'retries': 30,
                'fragment_retries': 30,
                'skip_unavailable_fragments': True,
                'ignoreerrors': True,
                'no_check_certificate': True,
                'prefer_insecure': True,
                'sleep_interval': 5,
                'max_sleep_interval': 20,
                'sleep_interval_requests': 5,
                'max_sleep_interval_requests': 20,
                'extractor_args': {
                    'youtube': {
                        'player_client': ['ios'],
                        'player_skip': ['webpage', 'configs'],
                        'player_params': {'hl': 'en', 'gl': 'US'},
                    }
                },
                'noplaylist': True,
                'geo_bypass': True,
                'source_address': '0.0.0.0',
            }
        else:
            return {
                'format': 'worst[filesize<{Config.MAX_FILE_SIZE}]/worst',
                'outtmpl': os.path.join(self.download_path, '%(title)s.%(ext)s'),
                'quiet': True,
                'no_warnings': True,
                'merge_output_format': 'mp4',
                # Ultimate-level headers - iOS YouTube app
                'http_headers': {
                    'User-Agent': 'com.google.ios.youtube/18.11.1 (iPhone; iOS 17.1.2; Scale/3.00)',
                    'Accept': '*/*',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'Connection': 'keep-alive',
                    'X-YouTube-Client-Name': '2',
                    'X-YouTube-Client-Version': '2.20231219.05.00',
                    'X-YouTube-Device': 'iPhone',
                    'X-YouTube-Platform': 'iOS',
                },
                'retries': 30,
                'fragment_retries': 30,
                'skip_unavailable_fragments': True,
                'ignoreerrors': True,
                'no_check_certificate': True,
                'prefer_insecure': True,
                'sleep_interval': 5,
                'max_sleep_interval': 20,
                'sleep_interval_requests': 5,
                'max_sleep_interval_requests': 20,
                'extractor_args': {
                    'youtube': {
                        'player_client': ['ios'],
                        'player_skip': ['webpage', 'configs'],
                        'player_params': {'hl': 'en', 'gl': 'US'},
                    }
                },
                'noplaylist': True,
                'geo_bypass': True,
                'source_address': '0.0.0.0',
            }
    
    def _get_quantum_fallback_options(self, format_type: str, quality: str) -> Dict:
        """Get quantum-level yt-dlp options for when all other methods fail"""
        if format_type in ['mp3', 'audio']:
            return {
                'format': 'worstaudio/worst',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '32',
                }],
                'outtmpl': os.path.join(self.download_path, '%(title)s.%(ext)s'),
                'quiet': True,
                'no_warnings': True,
                'extractaudio': True,
                'audioformat': 'mp3',
                'audioquality': '0',
                # Quantum-level headers - Smart TV YouTube app
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (SMART-TV; Linux; Tizen 7.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'Connection': 'keep-alive',
                    'Upgrade-Insecure-Requests': '1',
                    'Sec-Fetch-Dest': 'document',
                    'Sec-Fetch-Mode': 'navigate',
                    'Sec-Fetch-Site': 'none',
                    'Sec-Fetch-User': '?1',
                    'Cache-Control': 'no-cache',
                    'Pragma': 'no-cache',
                },
                'retries': 50,
                'fragment_retries': 50,
                'skip_unavailable_fragments': True,
                'ignoreerrors': True,
                'no_check_certificate': True,
                'prefer_insecure': True,
                'sleep_interval': 10,
                'max_sleep_interval': 30,
                'sleep_interval_requests': 10,
                'max_sleep_interval_requests': 30,
                'extractor_args': {
                    'youtube': {
                        'player_client': ['web'],
                        'player_skip': ['webpage', 'configs'],
                        'player_params': {'hl': 'en', 'gl': 'US'},
                    }
                },
                'noplaylist': True,
                'geo_bypass': True,
                'source_address': '0.0.0.0',
            }
        else:
            return {
                'format': 'worst[filesize<{Config.MAX_FILE_SIZE}]/worst',
                'outtmpl': os.path.join(self.download_path, '%(title)s.%(ext)s'),
                'quiet': True,
                'no_warnings': True,
                'merge_output_format': 'mp4',
                # Quantum-level headers - Smart TV YouTube app
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (SMART-TV; Linux; Tizen 7.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'Connection': 'keep-alive',
                    'Upgrade-Insecure-Requests': '1',
                    'Sec-Fetch-Dest': 'document',
                    'Sec-Fetch-Mode': 'navigate',
                    'Sec-Fetch-Site': 'none',
                    'Sec-Fetch-User': '?1',
                    'Cache-Control': 'no-cache',
                    'Pragma': 'no-cache',
                },
                'retries': 50,
                'fragment_retries': 50,
                'skip_unavailable_fragments': True,
                'ignoreerrors': True,
                'no_check_certificate': True,
                'prefer_insecure': True,
                'sleep_interval': 10,
                'max_sleep_interval': 30,
                'sleep_interval_requests': 10,
                'max_sleep_interval_requests': 30,
                'extractor_args': {
                    'youtube': {
                        'player_client': ['web'],
                        'player_skip': ['webpage', 'configs'],
                        'player_params': {'hl': 'en', 'gl': 'US'},
                    }
                },
                'noplaylist': True,
                'geo_bypass': True,
                'source_address': '0.0.0.0',
            }
    
    def cleanup_file(self, file_path: str):
        """Remove downloaded file after sending"""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            print(f"Error cleaning up file {file_path}: {e}") 