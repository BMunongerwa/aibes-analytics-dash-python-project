import sys
import os
import threading
import time
import webbrowser
from pystray import Icon, Menu, MenuItem
from PIL import Image, ImageDraw
import logging

# Import the Dash app
from app import app

# Set up logging
logging.basicConfig(
    filename='aibes_tray.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DashboardManager:
    """Manages the Dash application server"""
    
    def __init__(self, host='0.0.0.0', port=8050):
        self.host = host
        self.port = port
        self.server_thread = None
        self.is_running = False
        
    def start_server(self):
        """Start the Dash server in a background thread"""
        if not self.is_running:
            self.is_running = True
            self.server_thread = threading.Thread(
                target=self._run_server,
                daemon=True
            )
            self.server_thread.start()
            logger.info("Dash server started")
            return True
        return False
    
    def _run_server(self):
        """Run the Dash server"""
        try:
            app.run(
                host=self.host,
                port=self.port,
                debug=False,
                use_reloader=False
            )
        except Exception as e:
            logger.error(f"Error running server: {e}")
            self.is_running = False


class TrayApp:
    """System tray application for AIEBAS Dashboard"""
    
    def __init__(self):
        self.dashboard = DashboardManager()
        self.icon = None
        
    def create_icon_image(self):
        """Create a simple tray icon image"""
        try:
            # Try to load from assets
            img_path = os.path.join(
                os.path.dirname(__file__),
                'assets',
                'aibes.png'
            )
            if os.path.exists(img_path):
                return Image.open(img_path)
        except Exception:
            pass
        
        # Fallback: create a simple icon
        size = 64
        image = Image.new('RGB', (size, size), color=(31, 119, 180))
        draw = ImageDraw.Draw(image)
        draw.text((10, 20), "AIBES", fill='white')
        return image
    
    def open_dashboard(self):
        """Open the dashboard in the browser"""
        url = f'http://{self.dashboard.host}:{self.dashboard.port}'
        webbrowser.open(url)
        logger.info(f"Opened dashboard: {url}")
    
    def on_start(self):
        """Start the dashboard server"""
        if self.dashboard.start_server():
            time.sleep(1)  # Wait for server to start
            self.open_dashboard()
    
    def on_open(self):
        """Open existing dashboard"""
        self.open_dashboard()
    
    def on_exit(self, icon):
        """Exit the application"""
        icon.stop()
        logger.info("Tray app exiting")
        os._exit(0)
    
    def run(self):
        """Run the tray application"""
        # Start the dashboard server immediately
        self.dashboard.start_server()
        
        # Wait for server to initialize
        time.sleep(2)
        
        # Open browser
        self.open_dashboard()
        
        # Create tray menu
        menu = Menu(
            MenuItem('Open Dashboard', self.on_open),
            MenuItem('-', None),
            MenuItem('Exit', self.on_exit)
        )
        
        # Create and run icon
        image = self.create_icon_image()
        self.icon = Icon('AIBES Dashboard', image, menu=menu)
        self.icon.run()


def main():
    """Main entry point"""
    app_tray = TrayApp()
    app_tray.run()


if __name__ == '__main__':
    main()
