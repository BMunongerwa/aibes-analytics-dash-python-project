import sqlite3
import logging
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_settings_db_path():
    """Resolve the application settings DB path in both dev and PyInstaller builds."""
    if getattr(sys, 'frozen', False):
        base_dir = Path(sys._MEIPASS)
    else:
        base_dir = Path(__file__).resolve().parents[1]

    return base_dir / 'settings.db'


def initialize_audit_table():
    """Create the audit_logs table in the settings database if it doesn't exist."""
    db_path = get_settings_db_path()
    try:
        os.makedirs(db_path.parent, exist_ok=True)
        with sqlite3.connect(str(db_path)) as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id TEXT PRIMARY KEY,
                    user_id TEXT,
                    username TEXT,
                    action TEXT NOT NULL,
                    description TEXT,
                    source TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            conn.commit()
        logger.info("Audit audit_logs table initialized successfully")
        return True
    except Exception as e:
        logger.error(f"Error initializing audit_logs table: {e}")
        return False


def log_audit_event(action, description, user_id=None, username=None, source=None):
    """Write an audit event to the audit_logs table."""
    db_path = get_settings_db_path()
    try:
        os.makedirs(db_path.parent, exist_ok=True)
        with sqlite3.connect(str(db_path)) as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id TEXT PRIMARY KEY,
                    user_id TEXT,
                    username TEXT,
                    action TEXT NOT NULL,
                    description TEXT,
                    source TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            insert_query = '''
                INSERT INTO audit_logs (id, user_id, username, action, description, source, created_at)
                VALUES (:id, :user_id, :username, :action, :description, :source, :created_at)
            '''
            conn.execute(insert_query, {
                'id': str(uuid.uuid4()),
                'user_id': user_id,
                'username': username,
                'action': action,
                'description': description,
                'source': source,
                'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            conn.commit()
        logger.info(f"Audit event logged: {action} | user={username or user_id}")
        return True
    except Exception as e:
        logger.error(f"Error logging audit event: {e}")
        return False


def fetch_audit_events(limit=100):
    """Optional helper to read recent audit log events."""
    db_path = get_settings_db_path()
    try:
        with sqlite3.connect(str(db_path)) as conn:
            cursor = conn.execute(
                'SELECT id, user_id, username, action, description, source, created_at '
                'FROM audit_logs ORDER BY created_at DESC LIMIT :limit',
                {'limit': limit}
            )
            rows = cursor.fetchall()
            return [dict(zip([column[0] for column in cursor.description], row)) for row in rows]
    except Exception as e:
        logger.error(f"Error fetching audit events: {e}")
        return []
