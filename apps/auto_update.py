"""
Auto-update module for AIBES Dashboard
Handles version checking and application updates
"""

import os
import json
import shutil
import logging
import requests
import zipfile
import tempfile
from datetime import datetime
from pathlib import Path
import threading
import time

logger = logging.getLogger(__name__)


class ApplicationUpdater:
    """Manages application updates for EXE distribution"""
    
    def __init__(self, app_name="AIBES_Dashboard", update_server_url=None):
        """
        Initialize the updater
        
        Args:
            app_name: Name of the application
            update_server_url: URL where updates are hosted (e.g., http://your-server.com/updates)
        """
        self.app_name = app_name
        self.update_server_url = update_server_url
        
        # Determine application root directory
        if getattr(__import__('sys'), 'frozen', False):
            # Running as compiled executable
            self.app_dir = os.path.dirname(__import__('sys').executable)
        else:
            # Running as script
            self.app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        self.version_file = os.path.join(self.app_dir, 'version.json')
        self.backup_dir = os.path.join(self.app_dir, '.backup')
        self.update_temp_dir = os.path.join(self.app_dir, '.update_temp')
        
        # Create backup directory if it doesn't exist
        os.makedirs(self.backup_dir, exist_ok=True)
        
    def get_current_version(self):
        """Get the current application version"""
        if os.path.exists(self.version_file):
            try:
                with open(self.version_file, 'r') as f:
                    data = json.load(f)
                    return data.get('version', '1.0.0')
            except Exception as e:
                logger.error(f"Error reading version file: {e}")
                return '1.0.0'
        return '1.0.0'
    
    def set_current_version(self, version):
        """Update the version file"""
        try:
            version_data = {
                'version': version,
                'updated_at': datetime.now().isoformat(),
                'app_name': self.app_name
            }
            with open(self.version_file, 'w') as f:
                json.dump(version_data, f, indent=2)
            logger.info(f"Version updated to {version}")
            return True
        except Exception as e:
            logger.error(f"Error updating version file: {e}")
            return False
    
    def check_for_updates(self):
        """
        Check if an update is available
        
        Returns:
            dict: {'available': bool, 'version': str, 'release_notes': str, 'download_url': str}
        """
        if not self.update_server_url:
            logger.warning("Update server URL not configured")
            return {'available': False, 'message': 'Update server not configured'}
        
        try:
            current_version = self.get_current_version()
            
            # Request update manifest from server
            response = requests.get(
                f"{self.update_server_url}/manifest.json",
                timeout=10
            )
            response.raise_for_status()
            
            manifest = response.json()
            latest_version = manifest.get('version')
            
            logger.info(f"Current version: {current_version}, Latest version: {latest_version}")
            
            if self._version_compare(current_version, latest_version) < 0:
                return {
                    'available': True,
                    'version': latest_version,
                    'release_notes': manifest.get('release_notes', ''),
                    'download_url': f"{self.update_server_url}/{manifest.get('filename')}",
                    'file_size': manifest.get('file_size', 0),
                    'checksum': manifest.get('checksum', '')
                }
            else:
                return {'available': False, 'message': 'Application is up to date'}
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Error checking for updates: {e}")
            return {'available': False, 'error': str(e)}
        except Exception as e:
            logger.error(f"Unexpected error during update check: {e}")
            return {'available': False, 'error': str(e)}
    
    def download_update(self, download_url, progress_callback=None):
        """
        Download an update
        
        Args:
            download_url: URL to download the update from
            progress_callback: Optional callback function for progress (bytes_downloaded, total_bytes)
            
        Returns:
            tuple: (success: bool, file_path: str or None, error: str or None)
        """
        os.makedirs(self.update_temp_dir, exist_ok=True)
        
        try:
            update_file = os.path.join(self.update_temp_dir, 'update.zip')
            
            response = requests.get(download_url, stream=True, timeout=60)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0
            
            with open(update_file, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        if progress_callback:
                            progress_callback(downloaded, total_size)
            
            logger.info(f"Update downloaded successfully: {update_file}")
            return True, update_file, None
            
        except Exception as e:
            logger.error(f"Error downloading update: {e}")
            return False, None, str(e)
    
    def install_update(self, update_file, version):
        """
        Install an update from a zip file
        
        Args:
            update_file: Path to the update zip file
            version: Version string for the update
            
        Returns:
            dict: {'success': bool, 'message': str}
        """
        try:
            # Create backup of current application
            backup_path = os.path.join(
                self.backup_dir,
                f"backup_{self.get_current_version()}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            )
            
            logger.info(f"Creating backup at {backup_path}")
            self._backup_application(backup_path)
            
            # Extract update
            logger.info(f"Installing update from {update_file}")
            with zipfile.ZipFile(update_file, 'r') as zip_ref:
                zip_ref.extractall(self.app_dir)
            
            # Update version file
            if self.set_current_version(version):
                logger.info(f"Successfully installed version {version}")
                return {'success': True, 'message': f'Update installed successfully'}
            else:
                # Restore from backup if version update failed
                logger.error("Failed to update version file, attempting restore")
                self._restore_backup(backup_path)
                return {'success': False, 'message': 'Failed to update version file'}
                
        except zipfile.BadZipFile as e:
            logger.error(f"Corrupted update file: {e}")
            return {'success': False, 'message': 'Corrupted update file'}
        except Exception as e:
            logger.error(f"Error installing update: {e}")
            return {'success': False, 'message': f'Installation error: {str(e)}'}
    
    def _backup_application(self, backup_path):
        """Create a backup of important application files"""
        try:
            os.makedirs(backup_path, exist_ok=True)
            
            # Backup important directories/files (customize as needed)
            backup_items = [
                os.path.join(self.app_dir, 'version.json'),
                os.path.join(self.app_dir, 'apps'),
                os.path.join(self.app_dir, 'assets'),
                os.path.join(self.app_dir, 'templates'),
            ]
            
            for item in backup_items:
                if os.path.exists(item):
                    dest = os.path.join(backup_path, os.path.basename(item))
                    if os.path.isdir(item):
                        shutil.copytree(item, dest, dirs_exist_ok=True)
                    else:
                        shutil.copy2(item, dest)
            
            logger.info(f"Backup created at {backup_path}")
            return True
        except Exception as e:
            logger.error(f"Error creating backup: {e}")
            return False
    
    def _restore_backup(self, backup_path):
        """Restore application from backup"""
        try:
            if os.path.exists(backup_path):
                for item in os.listdir(backup_path):
                    src = os.path.join(backup_path, item)
                    dest = os.path.join(self.app_dir, item)
                    
                    if os.path.exists(dest):
                        if os.path.isdir(dest):
                            shutil.rmtree(dest)
                        else:
                            os.remove(dest)
                    
                    if os.path.isdir(src):
                        shutil.copytree(src, dest)
                    else:
                        shutil.copy2(src, dest)
                
                logger.info("Restored from backup successfully")
                return True
        except Exception as e:
            logger.error(f"Error restoring backup: {e}")
        return False
    
    def cleanup_temp_files(self):
        """Clean up temporary update files"""
        try:
            if os.path.exists(self.update_temp_dir):
                shutil.rmtree(self.update_temp_dir)
                logger.info("Cleaned up temporary files")
        except Exception as e:
            logger.error(f"Error cleaning up temp files: {e}")
    
    def cleanup_old_backups(self, keep_count=5):
        """
        Clean up old backup files, keeping only the most recent ones
        
        Args:
            keep_count: Number of backups to keep
        """
        try:
            backups = sorted(
                [d for d in os.listdir(self.backup_dir) 
                 if os.path.isdir(os.path.join(self.backup_dir, d))],
                reverse=True
            )
            
            for old_backup in backups[keep_count:]:
                backup_path = os.path.join(self.backup_dir, old_backup)
                shutil.rmtree(backup_path)
                logger.info(f"Removed old backup: {old_backup}")
        except Exception as e:
            logger.error(f"Error cleaning up old backups: {e}")
    
    @staticmethod
    def _version_compare(v1, v2):
        """
        Compare two version strings
        
        Returns:
            -1 if v1 < v2
            0 if v1 == v2
            1 if v1 > v2
        """
        def normalize(v):
            return [int(x) for x in v.split('.')]
        
        try:
            parts1 = normalize(v1)
            parts2 = normalize(v2)
            
            # Pad with zeros
            while len(parts1) < len(parts2):
                parts1.append(0)
            while len(parts2) < len(parts1):
                parts2.append(0)
            
            for p1, p2 in zip(parts1, parts2):
                if p1 < p2:
                    return -1
                elif p1 > p2:
                    return 1
            return 0
        except:
            return 0
    
    def check_for_updates_async(self, callback=None):
        """
        Check for updates in a background thread
        
        Args:
            callback: Function to call with update info (optional)
        """
        def _check():
            result = self.check_for_updates()
            if callback:
                callback(result)
        
        thread = threading.Thread(target=_check, daemon=True)
        thread.start()
        return thread


class UpdateScheduler:
    """Schedule periodic update checks"""
    
    def __init__(self, updater, check_interval_hours=24):
        """
        Initialize the scheduler
        
        Args:
            updater: ApplicationUpdater instance
            check_interval_hours: How often to check for updates
        """
        self.updater = updater
        self.check_interval = check_interval_hours * 3600  # Convert to seconds
        self.running = False
        self.thread = None
    
    def start(self):
        """Start the update scheduler"""
        if not self.running:
            self.running = True
            self.thread = threading.Thread(target=self._scheduler_loop, daemon=True)
            self.thread.start()
            logger.info("Update scheduler started")
    
    def stop(self):
        """Stop the update scheduler"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info("Update scheduler stopped")
    
    def _scheduler_loop(self):
        """Main scheduler loop"""
        while self.running:
            try:
                logger.debug("Checking for updates in background")
                result = self.updater.check_for_updates()
                if result.get('available'):
                    logger.info(f"Update available: {result.get('version')}")
                    # You can emit an event or notification here
            except Exception as e:
                logger.error(f"Error in scheduler loop: {e}")
            
            # Sleep for the specified interval
            time.sleep(self.check_interval)
