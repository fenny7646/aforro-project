from rest_framework.throttling import SimpleRateThrottle


class SuggestRateThrottle(SimpleRateThrottle):
    """
    Rate limiter for Autocomplete suggestions API:
    Limits to 20 requests per minute per IP/User as per requirement.
    Uses Redis cache backend.
    """
    scope = 'suggest'
    rate = '20/minute'

    def get_cache_key(self, request, view):
        if request.user.is_authenticated:
            ident = str(request.user.pk)
        else:
            ident = self.get_ident(request)

        return self.cache_format % {
            'scope': self.scope,
            'ident': ident
        }
