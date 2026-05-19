#!/usr/bin/env python3
"""
Verification script to check logo deployment setup
Run this before building the EXE to ensure everything is configured correctly
"""

import os
import sys
from pathlib import Path

def check_logo_deployment():
    """Check if logo deployment is properly configured"""
    
    print("=" * 70)
    print("LOGO DEPLOYMENT VERIFICATION")
    print("=" * 70)
    
    # Get project root
    project_root = os.path.dirname(os.path.abspath(__file__))
    
    # Check 1: Logos folder exists
    print("\n[1] Checking logos folder...")
    logos_dir = os.path.join(project_root, "logos")
    if os.path.exists(logos_dir):
        print(f"    ✓ Logos folder exists at: {logos_dir}")
    else:
        print(f"    ✗ Logos folder NOT found at: {logos_dir}")
        print(f"    → Please create the 'logos' folder in project root")
        return False
    
    # Check 2: logo.png file exists
    print("\n[2] Checking logo.png file...")
    logo_file = os.path.join(logos_dir, "logo.png")
    if os.path.exists(logo_file):
        file_size = os.path.getsize(logo_file)
        print(f"    ✓ logo.png exists at: {logo_file}")
        print(f"      File size: {file_size} bytes")
    else:
        print(f"    ✗ logo.png NOT found at: {logo_file}")
        print(f"    → Please place your logo.png file in the 'logos' folder")
        return False
    
    # Check 3: build_exe.spec includes logos
    print("\n[3] Checking build_exe.spec configuration...")
    spec_file = os.path.join(project_root, "build_exe.spec")
    if os.path.exists(spec_file):
        with open(spec_file, 'r') as f:
            spec_content = f.read()
        
        if "'logos'" in spec_content or '"logos"' in spec_content:
            print(f"    ✓ build_exe.spec includes 'logos' in datas")
        else:
            print(f"    ✗ build_exe.spec does NOT include 'logos' folder")
            print(f"    → Add ('logos', 'logos') to the datas parameter")
            return False
    else:
        print(f"    ✗ build_exe.spec NOT found at: {spec_file}")
        return False
    
    # Check 4: welcome.py has logo loading logic
    print("\n[4] Checking welcome.py logo loading logic...")
    welcome_file = os.path.join(project_root, "apps", "welcome.py")
    if os.path.exists(welcome_file):
        with open(welcome_file, 'r') as f:
            welcome_content = f.read()
        
        if "getattr(sys, 'frozen'" in welcome_content and "logos" in welcome_content:
            print(f"    ✓ welcome.py has exe detection and logo logic")
        else:
            print(f"    ✗ welcome.py missing exe detection or logo logic")
            return False
    else:
        print(f"    ✗ welcome.py NOT found at: {welcome_file}")
        return False
    
    # Check 5: settings.py has logo loading logic
    print("\n[5] Checking settings.py logo loading logic...")
    settings_file = os.path.join(project_root, "apps", "settings.py")
    if os.path.exists(settings_file):
        with open(settings_file, 'r') as f:
            settings_content = f.read()
        
        if "import sys" in settings_content and "getattr(sys, 'frozen'" in settings_content:
            print(f"    ✓ settings.py has sys import and exe detection")
        else:
            print(f"    ✗ settings.py missing sys import or exe detection")
            return False
    else:
        print(f"    ✗ settings.py NOT found at: {settings_file}")
        return False
    
    # Check 6: app.py has serve-logo route
    print("\n[6] Checking app.py serve-logo route...")
    app_file = os.path.join(project_root, "app.py")
    if os.path.exists(app_file):
        with open(app_file, 'r') as f:
            app_content = f.read()
        
        if "serve_logo" in app_content and "/serve-logo/" in app_content:
            print(f"    ✓ app.py has serve_logo route")
        else:
            print(f"    ✗ app.py missing serve_logo route")
            return False
    else:
        print(f"    ✗ app.py NOT found at: {app_file}")
        return False
    
    print("\n" + "=" * 70)
    print("✓ ALL CHECKS PASSED - Ready to build EXE")
    print("=" * 70)
    print("\nNext steps:")
    print("1. Run: python build_exe.py")
    print("2. Wait for build to complete")
    print("3. Verify logo in dist/logos/logo.png")
    print("4. Run dist/AIEBAS-Dashboard.exe")
    print("5. Check if logo appears on welcome page")
    print("\n" + "=" * 70)
    
    return True

if __name__ == "__main__":
    success = check_logo_deployment()
    sys.exit(0 if success else 1)
