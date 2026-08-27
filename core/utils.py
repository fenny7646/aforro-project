import hashlib
import json
from django.core.cache import cache

INVENTORY_CACHE_PREFIX = "store_inventory"
AUTOCOMPLETE_CACHE_PREFIX = "suggest"
SEARCH_CACHE_PREFIX = "product_search"


def get_inventory_cache_key(store_id: int) -> str:
    """Generate cache key for store inventory listing."""
    return f"{INVENTORY_CACHE_PREFIX}:{store_id}"


def get_autocomplete_cache_key(query: str) -> str:
    """Generate cache key for autocomplete suggestion queries."""
    normalized_q = query.strip().lower()
    return f"{AUTOCOMPLETE_CACHE_PREFIX}:{normalized_q}"


def get_search_cache_key(params: dict) -> str:
    """Generate deterministic MD5 hash cache key for search parameters."""
    serialized = json.dumps(params, sort_keys=True)
    hash_digest = hashlib.md5(serialized.encode('utf-8')).hexdigest()
    return f"{SEARCH_CACHE_PREFIX}:{hash_digest}"


def invalidate_store_inventory_cache(store_id: int) -> None:
    """Invalidate cached inventory for a specific store."""
    cache_key = get_inventory_cache_key(store_id)
    cache.delete(cache_key)


def invalidate_all_inventory_caches() -> None:
    """Clear all inventory caches matching pattern if supported by backend."""
    try:
        from django_redis import get_redis_connection
        con = get_redis_connection("default")
        keys = con.keys(f"*{INVENTORY_CACHE_PREFIX}*")
        if keys:
            con.delete(*keys)
    except Exception:
        # Fallback for locmem / non-redis caches
        pass


def invalidate_autocomplete_cache() -> None:
    """Clear autocomplete caches."""
    try:
        from django_redis import get_redis_connection
        con = get_redis_connection("default")
        keys = con.keys(f"*{AUTOCOMPLETE_CACHE_PREFIX}*")
        if keys:
            con.delete(*keys)
    except Exception:
        pass
