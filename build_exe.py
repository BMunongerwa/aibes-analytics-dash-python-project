"""
Build script for creating the AIEBAS Dashboard executable
Run this script to build the EXE file with system tray menu
"""

import subprocess
import sys
import os
import shutil

def build_exe():
    """Build the executable using PyInstaller"""
    print("=" * 60)
    print("Building AIEBAS Dashboard EXE with System Tray Menu")
    print("=" * 60)
    
    # Check if PyInstaller is installed
    try:
        import PyInstaller
        print(f"[OK] PyInstaller found: {PyInstaller.__version__}")
    except ImportError:
        print("[INFO] PyInstaller not found. Installing...")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'pyinstaller'])
    
    # Clean old builds
    print("\nCleaning old builds...")
    if os.path.exists('build'):
        shutil.rmtree('build')
        print("[OK] Removed old build directory")
    
    if os.path.exists('dist'):
        shutil.rmtree('dist')
        print("[OK] Removed old dist directory")
    
    # Build the executable
    print("\nBuilding executable...")
    try:
        subprocess.check_call([
            sys.executable, '-m', 'PyInstaller',
            'build_exe.spec'
        ])
        print("\n" + "=" * 60)
        print("[SUCCESS] Build completed successfully!")
        print("=" * 60)
        print("\nThe executable is located at: dist/AIEBAS-Dashboard.exe")
        print("\nFeatures:")
        print("  + System tray menu with start/stop controls")
        print("  + Real-time app status indicator")
        print("  + Direct dashboard launch from tray menu")
        print("  + Automatic app shutdown on exit")
        print("  + Shareable as a single EXE file")
        return True
    except subprocess.CalledProcessError as e:
        print(f"\n[ERROR] Build failed with error: {e}")
        return False

if __name__ == '__main__':
    success = build_exe()
    sys.exit(0 if success else 1)
