"""
Update Integration Helper - Add this to your main app (app.py or main.py)
Handles showing update dialogs and managing the update process
"""

import logging
from apps.auto_update import ApplicationUpdater, UpdateScheduler

logger = logging.getLogger(__name__)


class UpdateManager:
    """Manager for handling application updates in the UI"""
    
    def __init__(self, update_server_url=None, app_name="AIBES_Dashboard"):
        """
        Initialize the update manager
        
        Args:
            update_server_url: URL of the update server (e.g., http://192.168.1.100:5000/api/updates)
            app_name: Name of the application
        """
        self.updater = ApplicationUpdater(app_name=app_name, update_server_url=update_server_url)
        self.scheduler = UpdateScheduler(self.updater, check_interval_hours=24)
        self.update_callback = None
        self.update_available = False
        self.latest_update_info = None
    
    def set_update_callback(self, callback):
        """
        Set callback for when an update is available
        
        Args:
            callback: Function that takes update_info dict as parameter
        """
        self.update_callback = callback
    
    def check_for_updates_sync(self):
        """Synchronously check for updates (blocking)"""
        logger.info("Checking for updates...")
        result = self.updater.check_for_updates()
        
        if result.get('available'):
            self.update_available = True
            self.latest_update_info = result
            logger.info(f"Update available: {result.get('version')}")
            
            if self.update_callback:
                self.update_callback(result)
        
        return result
    
    def check_for_updates_async(self):
        """Asynchronously check for updates (non-blocking)"""
        logger.info("Checking for updates (async)...")
        self.updater.check_for_updates_async(callback=self._on_update_check_complete)
    
    def _on_update_check_complete(self, result):
        """Internal callback for async update checks"""
        if result.get('available'):
            self.update_available = True
            self.latest_update_info = result
            logger.info(f"Update available: {result.get('version')}")
            
            if self.update_callback:
                self.update_callback(result)
    
    def download_and_install_update(self, progress_callback=None):
        """
        Download and install the latest update
        
        Args:
            progress_callback: Optional callback for progress (bytes_downloaded, total_bytes)
            
        Returns:
            dict: {'success': bool, 'message': str}
        """
        if not self.latest_update_info:
            return {'success': False, 'message': 'No update information available'}
        
        logger.info(f"Starting download of version {self.latest_update_info.get('version')}")
        
        # Download the update
        success, filepath, error = self.updater.download_update(
            self.latest_update_info.get('download_url'),
            progress_callback=progress_callback
        )
        
        if not success:
            return {'success': False, 'message': f'Download failed: {error}'}
        
        # Install the update
        logger.info("Installing update...")
        result = self.updater.install_update(filepath, self.latest_update_info.get('version'))
        
        # Cleanup
        self.updater.cleanup_temp_files()
        self.updater.cleanup_old_backups(keep_count=5)
        
        if result['success']:
            logger.info("Update installed successfully")
            self.update_available = False
            self.latest_update_info = None
        
        return result
    
    def start_background_checks(self):
        """Start periodic background update checks"""
        self.scheduler.start()
    
    def stop_background_checks(self):
        """Stop periodic background update checks"""
        self.scheduler.stop()
    
    def get_current_version(self):
        """Get the current application version"""
        return self.updater.get_current_version()
