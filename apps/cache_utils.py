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

def cached_batch_ageing_fetch(user_id, engine, customer_ids, timeout=2400):
    """Fetch ageing analyses for a batch of customer IDs with optimized caching.
    
    This function creates a hash of the customer IDs to use as a cache key,
    allowing efficient batch fetching and caching of ageing data.
    
    Args:
        user_id: User identifier for cache scoping
        engine: Database engine connection
        customer_ids: List/tuple of customer IDs to fetch ageing data for
        timeout: Cache timeout in seconds (default 2400 = 40 minutes)
    
    Returns:
        pandas.DataFrame with ageing analyses data
    """
    if not customer_ids or user_id is None:
        return pd.DataFrame()
    
    # Create a hash of the sorted customer IDs for the cache key
    sorted_ids = sorted([str(cid) for cid in customer_ids if cid])
    ids_hash = hashlib.md5('|'.join(sorted_ids).encode()).hexdigest()[:8]
    cache_key = f'ageing_batch_{ids_hash}'
    
    # Check cache first
    cached = get_cache(user_id, cache_key)
    if cached is not None:
        try:
            return cached.copy()
        except Exception:
            return cached
    
    # Fetch from database if not cached
    try:
        placeholders = ','.join(['%s'] * len(sorted_ids))
        query = f"SELECT customer_account_id, bal_120_plus, bal_120, bal_90, bal_60, bal_30 FROM ageing_analyses WHERE customer_account_id IN ({placeholders})"
        df = pd.read_sql(query, engine, params=tuple(sorted_ids))
        
        # Store in cache
        try:
            set_cache(user_id, cache_key, df, timeout=timeout)
        except Exception:
            pass
        
        return df
    except Exception as e:
        print(f"Error in cached_batch_ageing_fetch: {e}")
        return pd.DataFrame()


def get_project_options(user_id, engine, timeout=7200):
    """Fetch and cache project options with long timeout (2 hours).
    
    Args:
        user_id: User identifier for cache scoping
        engine: Database engine connection
        timeout: Cache timeout in seconds (default 7200 = 2 hours)
    
    Returns:
        List of project option dicts with 'label' and 'value' keys
    """
    if user_id is None:
        return [{'label': 'All', 'value': 'All'}]
    
    cache_key = 'project_options'
    cached = get_cache(user_id, cache_key)
    if cached is not None:
        try:
            return cached
        except Exception:
            pass
    
    try:
        fallback_error = None
        for query in [
            "SELECT DISTINCT name FROM projects ORDER BY name",
            "SELECT DISTINCT name FROM Projects ORDER BY name",
            "SELECT DISTINCT name FROM projects WHERE deleted = 0 ORDER BY name",
            "SELECT DISTINCT name FROM Projects WHERE deleted = 0 ORDER BY name",
        ]:
            try:
                df = pd.read_sql(query, engine)
                break
            except Exception as exc:
                fallback_error = exc
                if "Unknown column 'deleted'" not in str(exc) and "Unknown column 'is_deleted'" not in str(exc):
                    raise
        else:
            if fallback_error is not None:
                raise fallback_error
            df = pd.DataFrame(columns=['name'])

        if df.empty:
            project_options = [{'label': 'All', 'value': 'All'}]
        else:
            project_names = sorted([p for p in df['name'].unique() if p])
            project_options = [{'label': 'All', 'value': 'All'}] + [{'label': p, 'value': p} for p in project_names]

        # Cache with long timeout
        set_cache(user_id, cache_key, project_options, timeout=timeout)
        return project_options
    except Exception as e:
        print(f"Error fetching project options: {e}")
        return [{'label': 'All', 'value': 'All'}]