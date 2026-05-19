"""
Update Server Handler - Flask blueprint for serving application updates
Place this file in your server to serve updates to client applications
"""

from flask import Blueprint, jsonify, send_file, request
import os
import json
import hashlib
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

update_bp = Blueprint('updates', __name__, url_prefix='/api/updates')

# Configuration - modify these to match your setup
UPDATE_DIR = '/path/to/updates'  # Change this to your updates directory
MANIFEST_FILE = os.path.join(UPDATE_DIR, 'manifest.json')


def calculate_file_hash(filepath, hash_func='sha256'):
    """Calculate hash of a file"""
    hash_obj = hashlib.new(hash_func)
    with open(filepath, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            hash_obj.update(chunk)
    return hash_obj.hexdigest()


@update_bp.route('/manifest.json', methods=['GET'])
def get_manifest():
    """
    Get the update manifest
    
    Returns JSON with:
    {
        "version": "1.1.0",
        "release_notes": "Description of changes",
        "filename": "app_update_1.1.0.zip",
        "file_size": 50000000,
        "checksum": "sha256hash",
        "released_at": "2026-05-07T10:00:00"
    }
    """
    try:
        if os.path.exists(MANIFEST_FILE):
            with open(MANIFEST_FILE, 'r') as f:
                manifest = json.load(f)
            return jsonify(manifest), 200
        else:
            return jsonify({'error': 'Manifest not found'}), 404
    except Exception as e:
        logger.error(f"Error reading manifest: {e}")
        return jsonify({'error': str(e)}), 500


@update_bp.route('/download/<version>', methods=['GET'])
def download_update(version):
    """
    Download update file
    
    Args:
        version: Version number (e.g., "1.1.0")
    """
    try:
        # Load manifest to get the filename for this version
        with open(MANIFEST_FILE, 'r') as f:
            manifest = json.load(f)
        
        if manifest.get('version') != version:
            return jsonify({'error': 'Version not found'}), 404
        
        filename = manifest.get('filename')
        filepath = os.path.join(UPDATE_DIR, filename)
        
        if not os.path.exists(filepath):
            logger.error(f"Update file not found: {filepath}")
            return jsonify({'error': 'File not found'}), 404
        
        logger.info(f"Download started for version {version}")
        return send_file(filepath, as_attachment=True, download_name=filename)
        
    except Exception as e:
        logger.error(f"Error downloading update: {e}")
        return jsonify({'error': str(e)}), 500


@update_bp.route('/upload', methods=['POST'])
def upload_update():
    """
    Upload a new update file and create manifest
    Requires authentication
    
    Form parameters:
    - file: The update zip file
    - version: Version number (e.g., "1.1.0")
    - release_notes: Description of changes
    - api_key: Authentication key
    """
    try:
        # Check authentication
        api_key = request.form.get('api_key')
        if not api_key or api_key != os.getenv('UPDATE_API_KEY', 'your-secret-key'):
            return jsonify({'error': 'Unauthorized'}), 401
        
        # Check required fields
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        version = request.form.get('version')
        release_notes = request.form.get('release_notes', '')
        
        if not version:
            return jsonify({'error': 'Version required'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'error': 'Empty filename'}), 400
        
        # Save the file
        os.makedirs(UPDATE_DIR, exist_ok=True)
        filename = f"app_update_{version}.zip"
        filepath = os.path.join(UPDATE_DIR, filename)
        
        file.save(filepath)
        
        # Calculate file hash
        file_hash = calculate_file_hash(filepath)
        file_size = os.path.getsize(filepath)
        
        # Create manifest
        manifest = {
            'version': version,
            'release_notes': release_notes,
            'filename': filename,
            'file_size': file_size,
            'checksum': file_hash,
            'released_at': datetime.now().isoformat()
        }
        
        # Save manifest
        with open(MANIFEST_FILE, 'w') as f:
            json.dump(manifest, f, indent=2)
        
        logger.info(f"Update uploaded successfully: version {version}")
        return jsonify({
            'success': True,
            'message': 'Update uploaded successfully',
            'manifest': manifest
        }), 200
        
    except Exception as e:
        logger.error(f"Error uploading update: {e}")
        return jsonify({'error': str(e)}), 500


@update_bp.route('/status', methods=['GET'])
def update_status():
    """Get current available update information"""
    try:
        if os.path.exists(MANIFEST_FILE):
            with open(MANIFEST_FILE, 'r') as f:
                manifest = json.load(f)
            return jsonify({
                'available': True,
                'manifest': manifest
            }), 200
        else:
            return jsonify({'available': False}), 200
    except Exception as e:
        logger.error(f"Error getting update status: {e}")
        return jsonify({'error': str(e)}), 500


# Integration function for your Flask app
def register_update_routes(app, updates_directory):
    """
    Register update routes in your Flask app
    
    Usage:
        from update_server import register_update_routes
        register_update_routes(app, '/var/updates')
    """
    global UPDATE_DIR, MANIFEST_FILE
    UPDATE_DIR = updates_directory
    MANIFEST_FILE = os.path.join(UPDATE_DIR, 'manifest.json')
    app.register_blueprint(update_bp)
