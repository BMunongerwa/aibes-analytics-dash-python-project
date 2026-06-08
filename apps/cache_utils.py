import hashlib
import pandas as pd

cache = None

# Fallback simple dictionary cache when Flask-Caching is not initialized
_FALLBACK_CACHE = {}


def init_cache(cache_obj):
    """Initialize the shared cache object from the Flask application."""
    global cache
    cache = cache_obj


def _make_key(user_id, key):
    return f"user:{user_id}:{key}"


def _make_sql_key(sql, params):
    # Convert SQLAlchemy text() objects to string
    sql_str = str(sql) if sql is not None else ''
    raw = sql_str + '||' + (repr(params) if params is not None else '')
    return hashlib.md5(raw.encode('utf-8')).hexdigest()


def set_cache(user_id, key, value, timeout=600):
    cache_key = _make_key(user_id, key)
    if cache is not None:
        try:
            cache.set(cache_key, value, timeout=timeout)
            return
        except Exception:
            pass

    _FALLBACK_CACHE[cache_key] = (value, timeout)


def get_cache(user_id, key):
    cache_key = _make_key(user_id, key)
    if cache is not None:
        try:
            return cache.get(cache_key)
        except Exception:
            pass

    item = _FALLBACK_CACHE.get(cache_key)
    if not item:
        return None
    value, _ = item
    return value


def clear_user_cache(user_id):
    prefix = f"user:{user_id}:"
    keys = [k for k in list(_FALLBACK_CACHE.keys()) if k.startswith(prefix)]
    for k in keys:
        _FALLBACK_CACHE.pop(k, None)
    if cache is not None:
        try:
            cache.clear()
        except Exception:
            pass


def clear_key(user_id, key):
    cache_key = _make_key(user_id, key)
    if cache is not None:
        try:
            cache.delete(cache_key)
            return
        except Exception:
            pass
    _FALLBACK_CACHE.pop(cache_key, None)


def clear_all():
    if cache is not None:
        try:
            cache.clear()
            return
        except Exception:
            pass
    _FALLBACK_CACHE.clear()


def cached_read_sql(user_id, engine, sql, params=None, cache_key=None, timeout=600):
    """Read SQL into DataFrame using cache keyed by (user_id, cache_key or hashed sql+params).

    Returns a pandas.DataFrame.
    """
    if user_id is None:
        return pd.read_sql(sql, engine, params=params)

    key = cache_key if cache_key else _make_sql_key(sql, params)
    cached = get_cache(user_id, key)
    if cached is not None:
        try:
            return cached.copy()
        except Exception:
            return cached

    df = pd.read_sql(sql, engine, params=params)
    try:
        set_cache(user_id, key, df, timeout=timeout)
    except Exception:
        pass
    return df
