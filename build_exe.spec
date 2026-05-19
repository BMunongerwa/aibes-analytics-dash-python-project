# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec file for AIEBAS Dashboard Tray Application
Builds a single executable file with system tray menu
"""

import sys
import os

block_cipher = None

# Collect all hidden imports needed for the app
hidden_imports = [
    'dash',
    'dash_bootstrap_components',
    'dash_mantine_components',
    'plotly',
    'flask',
    'flask_session',
    'pystray',
    'PIL',
    'pandas',
    'numpy',
    'scipy',
    'sklearn',
    'matplotlib',
    'requests',
    'sqlalchemy',
    'mysql',
    'mysql.connector',
]

a = Analysis(
    ['tray_app.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('assets', 'assets'),
        ('templates', 'templates'),
        ('apps', 'apps'),
        ('logos', 'logos'),
    ],
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludedimports=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='AIEBAS-Dashboard',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # Set to False to hide console window
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
