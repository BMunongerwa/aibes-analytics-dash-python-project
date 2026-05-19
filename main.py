import threading
import webbrowser
import os
import sys
import time
from pystray import Icon, Menu, MenuItem
from PIL import Image

# Import the Dash app instance from app.py
from app import app, server

def get_resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller bundle """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class DashboardTrayApp:
    def __init__(self):
        self.is_running = False
        self.server_thread = None
        self.host = "0.0.0.0"
        self.port = 8050

    def _run_server(self):
        """Internal method to run the Dash server."""
        try:
            # Run the Dash app server with debug=False for bundled executables
            app.run(host=self.host, port=self.port, debug=False, use_reloader=False)
        except Exception as e:
            print(f"Server Error: {e}")

    def start_dashboard(self, icon=None):
        """Starts the server in a background thread and opens the browser."""
        if not self.is_running:
            self.is_running = True
            self.server_thread = threading.Thread(target=self._run_server, daemon=True)
            self.server_thread.start()
            
            if icon:
                icon.notify("Starting AIBES Analytics Dashboard...", "AIBES Status")
            
            # Give the server a moment to bind to the port before opening the browser
            threading.Timer(2, lambda: webbrowser.open(f"http://{self.host}:{self.port}")).start()
        else:
            webbrowser.open(f"http://{self.host}:{self.port}")

    def stop_dashboard(self, icon):
        """Stops the status tracking (stopping a running thread requires a production server)."""
        if self.is_running:
            self.is_running = False
            icon.notify("Application access stopped. Exit to fully close.", "AIBES Status")

    def check_status(self, icon):
        """Displays the current status via a system notification."""
        status = "🟢 Running" if self.is_running else "🔴 Stopped"
        icon.notify(f"Dashboard is currently {status}", "AIBES Analytics")

    def on_quit(self, icon):
        """Stops the tray icon and exits the entire process."""
        self.is_running = False
        icon.stop()
        os._exit(0)

    def run(self):
        # Load the icon image from assets
        try:
            img_path = get_resource_path(os.path.join("assets", "aibes.png"))
            image = Image.open(img_path)
        except Exception:
            # Fallback icon if file is missing
            image = Image.new('RGB', (64, 64), color=(0, 123, 255))

        # Define the menu structure
        menu = Menu(
            MenuItem("Open Dashboard", self.start_dashboard, default=True),
            MenuItem("Stop Dashboard", self.stop_dashboard),
            MenuItem("Check Status", self.check_status),
            Menu.SEPARATOR,
            MenuItem("Exit Application", self.on_quit)
        )

        # Initialize and run the tray icon
        icon = Icon("AIBES_Analytics", image, "AIBES Analytics Dashboard", menu)
        icon.run()

if __name__ == "__main__":
    tray_app = DashboardTrayApp()
    tray_app.run()