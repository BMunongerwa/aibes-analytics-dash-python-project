import time
import threading
import logging
from sqlalchemy import create_engine, text

logger = logging.getLogger(__name__)


def start_auto_refresh(active_connections, cache_utils, interval_seconds=300, stop_event=None):
    """Run a background loop that clears per-user caches and performs a lightweight DB keepalive.

    - active_connections: dict-like mapping user_id -> connection_string
    - cache_utils: module (apps.cache_utils) with `clear_user_cache` helper
    - interval_seconds: how often to run (default 300s = 5 minutes)
    - stop_event: threading.Event to stop the loop
    """
    if stop_event is None:
        stop_event = threading.Event()

    logger.info(f"Starting auto-refresh thread (interval {interval_seconds}s)")

    try:
        while not stop_event.is_set():
            try:
                # Snapshot the connections to avoid mutation issues
                conns = dict(active_connections)
            except Exception:
                conns = {}

            for user_id, conn_str in conns.items():
                try:
                    # Clear user's cached items so next UI access fetches fresh data
                    try:
                        cache_utils.clear_user_cache(user_id)
                    except Exception:
                        logger.debug(f"Failed to clear cache for user {user_id}", exc_info=True)

                    # Light DB keepalive to avoid connection timeouts
                    if conn_str:
                        try:
                            if conn_str.startswith('mysql://'):
                                conn_str = conn_str.replace('mysql://', 'mysql+pymysql://')
                            engine = create_engine(conn_str, connect_args={"connect_timeout": 10})
                            with engine.connect() as conn:
                                conn.execute(text("SELECT 1"))
                            engine.dispose()
                        except Exception:
                            logger.debug(f"DB keepalive failed for user {user_id}", exc_info=True)
                except Exception:
                    logger.exception(f"Error during auto-refresh for user {user_id}")

            # Wait with the ability to stop early
            stop_event.wait(interval_seconds)
    except Exception:
        logger.exception("Auto-refresh thread terminated unexpectedly")
    finally:
        logger.info("Auto-refresh thread exiting")


def start_daemon_thread(active_connections, cache_utils, interval_seconds=300):
    stop_event = threading.Event()
    thread = threading.Thread(
        target=start_auto_refresh,
        args=(active_connections, cache_utils, interval_seconds, stop_event),
        daemon=True,
        name="aibes-auto-refresh"
    )
    thread.start()
    return thread, stop_event
