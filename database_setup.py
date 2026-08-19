import logging
import os
import urllib.parse
from threading import Lock
from typing import Dict, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

try:
    import pymysql
    pymysql.install_as_MySQLdb()
except ImportError:  # pragma: no cover - optional dependency
    pymysql = None

logger = logging.getLogger(__name__)

_AUTO_CONFIG_LOCK = Lock()
_AUTO_CONFIG_ATTEMPTED = False
_AUTO_CONFIG_SUCCESS = False
_CACHED_CONNECTION_STRING: Optional[str] = None
_CACHED_DETAILS: Optional[Dict[str, object]] = None


def build_default_connection_string() -> Optional[str]:
    """Build a MySQL connection string from environment variables or defaults."""
    connection_string = os.environ.get("AIBES_DB_CONNECTION_STRING")
    if connection_string and connection_string.strip():
        return connection_string.strip()

    host = os.environ.get("AIBES_DB_HOST", "localhost")
    port = os.environ.get("AIBES_DB_PORT", "3306")
    database = os.environ.get("AIBES_DB_NAME", "aibesleengate")
    username = os.environ.get("AIBES_DB_USER", "remote_user")
    password = os.environ.get("AIBES_DB_PASSWORD", "1213Bati#")

    if password:
        encoded_password = urllib.parse.quote_plus(password)
        return f"mysql+pymysql://{username}:{encoded_password}@{host}:{port}/{database}"

    return f"mysql+pymysql://{username}@{host}:{port}/{database}"


def get_engine_options() -> Dict[str, object]:
    """Build SQLAlchemy engine options for the configured database."""
    options: Dict[str, object] = {
        "pool_timeout": 30,
        "pool_recycle": 3600,
        "pool_pre_ping": True,
        "echo": False,
        "connect_args": {"connect_timeout": 10},
    }

    ssl_disabled = os.environ.get("AIBES_DB_SSL_DISABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
    ssl_mode = os.environ.get("AIBES_DB_SSL_MODE", "PREFERRED")
    ssl_ca = os.environ.get("AIBES_DB_SSL_CA", "").strip()

    if ssl_disabled:
        options["connect_args"]["ssl_disabled"] = True
    else:
        options["connect_args"]["ssl_disabled"] = False
        options["connect_args"]["ssl"] = {"ssl_mode": ssl_mode}
        if ssl_ca:
            options["connect_args"]["ssl"]["ssl_ca"] = ssl_ca

    return options


def test_database_connection(connection_string: Optional[str] = None) -> bool:
    """Test a database connection and return whether it is successful."""
    if not connection_string:
        connection_string = build_default_connection_string()
    if not connection_string:
        return False

    try:
        engine = create_engine(connection_string, **get_engine_options())
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except (SQLAlchemyError, Exception) as exc:
        logger.warning("Automatic database connection test failed: %s", exc)
        return False


def ensure_database_connection(session_obj=None) -> bool:
    """Automatically configure the shared database connection for the current session."""
    if session_obj is None:
        from flask import session as flask_session
        session_obj = flask_session

    existing_connection = session_obj.get("db_connection_string")
    if existing_connection:
        session_obj["db_connection_auto_configured"] = True
        return True

    global _AUTO_CONFIG_LOCK, _AUTO_CONFIG_ATTEMPTED, _AUTO_CONFIG_SUCCESS
    global _CACHED_CONNECTION_STRING, _CACHED_DETAILS

    with _AUTO_CONFIG_LOCK:
        if session_obj.get("db_connection_string"):
            session_obj["db_connection_auto_configured"] = True
            return True

        if _AUTO_CONFIG_ATTEMPTED:
            if _AUTO_CONFIG_SUCCESS and _CACHED_CONNECTION_STRING:
                session_obj["db_connection_string"] = _CACHED_CONNECTION_STRING
                session_obj["db_connection_details"] = _CACHED_DETAILS or {
                    "type": "auto",
                    "host": os.environ.get("AIBES_DB_HOST", "localhost"),
                    "port": os.environ.get("AIBES_DB_PORT", "3306"),
                    "database": os.environ.get("AIBES_DB_NAME", "aibesleengate"),
                    "username": os.environ.get("AIBES_DB_USER", "root"),
                }
                session_obj["db_connection_auto_configured"] = True
                return True
            return False

        _AUTO_CONFIG_ATTEMPTED = True

        connection_string = build_default_connection_string()
        if not connection_string:
            _AUTO_CONFIG_SUCCESS = False
            session_obj.pop("db_connection_string", None)
            session_obj.pop("db_connection_details", None)
            session_obj.pop("db_connection_auto_configured", None)
            return False

        try:
            engine = create_engine(connection_string, **get_engine_options())
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))

            _AUTO_CONFIG_SUCCESS = True
            _CACHED_CONNECTION_STRING = connection_string
            _CACHED_DETAILS = {
                "type": "auto",
                "host": os.environ.get("AIBES_DB_HOST", "localhost"),
                "port": os.environ.get("AIBES_DB_PORT", "3306"),
                "database": os.environ.get("AIBES_DB_NAME", "aibesleengate"),
                "username": os.environ.get("AIBES_DB_USER", "root"),
            }

            session_obj["db_connection_string"] = connection_string
            session_obj["db_connection_details"] = _CACHED_DETAILS
            session_obj["db_connection_auto_configured"] = True
            logger.info("Database connection configured automatically")
            return True
        except (SQLAlchemyError, Exception) as exc:
            _AUTO_CONFIG_SUCCESS = False
            session_obj.pop("db_connection_string", None)
            session_obj.pop("db_connection_details", None)
            session_obj.pop("db_connection_auto_configured", None)
            logger.warning("Automatic database connection setup failed: %s", exc)
            return False
