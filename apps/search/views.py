from django.core.cache import cache
from django.db.models import Q, Case, When, Value, IntegerField, OuterRef, Subquery
from django.db.models.functions import Coalesce
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

from core.pagination import StandardResultsSetPagination
from core.throttling import SuggestRateThrottle
from core.utils import get_autocomplete_cache_key, get_search_cache_key
from apps.products.models import Product
from apps.stores.models import Inventory
from .serializers import ProductSearchResultSerializer, AutocompleteResponseSerializer


class ProductSearchView(APIView):
    """
    Endpoint: GET /api/search/products/

    Supports:
    - Keyword search on product title, description, and category name
    - Optional filters: category (name or id), min_price, max_price, store_id, in_stock
    - Sorting: price (asc/desc), newest, relevance
    - Pagination metadata (page, page_size, total_count, total_pages)
    - If store_id is provided, includes product's inventory quantity for that store via Subquery
    """
    permission_classes = [AllowAny]
    pagination_class = StandardResultsSetPagination

    def get(self, request):
        query_params = request.query_params
        q = query_params.get('q', '').strip()
        category = query_params.get('category', '').strip()
        min_price = query_params.get('min_price')
        max_price = query_params.get('max_price')
        store_id = query_params.get('store_id')
        in_stock = query_params.get('in_stock', '').lower() in ('true', '1', 'yes')
        sort = query_params.get('sort', '').strip()

        queryset = Product.objects.select_related('category').all()

        # 1. Keyword search across title, description, and category name
        if q:
            queryset = queryset.filter(
                Q(title__icontains=q) |
                Q(description__icontains=q) |
                Q(category__name__icontains=q)
            )

        # 2. Category filter (by ID or name)
        if category:
            if category.isdigit():
                queryset = queryset.filter(category_id=int(category))
            else:
                queryset = queryset.filter(category__name__icontains=category)

        # 3. Price range filters
        if min_price:
            try:
                queryset = queryset.filter(price__gte=float(min_price))
            except ValueError:
                pass
        if max_price:
            try:
                queryset = queryset.filter(price__lte=float(max_price))
            except ValueError:
                pass

        # 4. Store-specific inventory annotation & filter
        if store_id:
            try:
                store_id_int = int(store_id)
                inventory_subquery = Inventory.objects.filter(
                    product=OuterRef('pk'),
                    store_id=store_id_int
                ).values('quantity')[:1]

                queryset = queryset.annotate(
                    store_inventory_quantity=Coalesce(
                        Subquery(inventory_subquery, output_field=IntegerField()),
                        Value(0)
                    )
                )

                if in_stock:
                    queryset = queryset.filter(store_inventory_quantity__gt=0)
            except ValueError:
                pass
        else:
            if in_stock:
                # Filter products in stock across any store
                queryset = queryset.filter(inventories__quantity__gt=0).distinct()

        # 5. Sorting
        if sort in ('price_asc', 'price'):
            queryset = queryset.order_by('price', '-id')
        elif sort in ('price_desc', '-price'):
            queryset = queryset.order_by('-price', '-id')
        elif sort == 'newest':
            queryset = queryset.order_by('-id')
        elif sort == 'relevance' and q:
            queryset = queryset.annotate(
                relevance_rank=Case(
                    When(title__iexact=q, then=Value(1)),
                    When(title__istartswith=q, then=Value(2)),
                    When(title__icontains=q, then=Value(3)),
                    When(category__name__icontains=q, then=Value(4)),
                    default=Value(5),
                    output_field=IntegerField()
                )
            ).order_by('relevance_rank', '-id')
        else:
            # Default sorting
            queryset = queryset.order_by('-id')

        # Pagination
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        if page is not None:
            serializer = ProductSearchResultSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = ProductSearchResultSerializer(queryset, many=True)
        return Response({'results': serializer.data}, status=status.HTTP_200_OK)


class AutocompleteSuggestView(APIView):
    """
    Endpoint: GET /api/search/suggest/?q=xxx

    Rules:
    - Minimum 3 characters required
    - Return up to 10 product titles
    - Prefix matches appear before general matches
    - Fast lightweight response
    - Rate limited to 20 requests per minute per IP via Redis
    - Redis cached for fast subsequent lookups
    """
    permission_classes = [AllowAny]
    throttle_classes = [SuggestRateThrottle]

    def get(self, request):
        query = request.query_params.get('q', '').strip()

        # Rule 1: Minimum 3 characters required
        if len(query) < 3:
            return Response(
                {
                    'error': 'Minimum 3 characters required for suggestions.',
                    'query': query,
                    'suggestions': [],
                    'count': 0
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Rule 2: Check Redis cache
        cache_key = get_autocomplete_cache_key(query)
        cached_suggestions = cache.get(cache_key)
        if cached_suggestions is not None:
            return Response(
                {
                    'query': query,
                    'suggestions': cached_suggestions,
                    'count': len(cached_suggestions),
                    'cached': True
                },
                status=status.HTTP_200_OK
            )

        # Rule 3: Prefix matches before general matches, limited to 10 distinct titles
        suggestions_qs = (
            Product.objects.filter(title__icontains=query)
            .annotate(
                rank=Case(
                    When(title__istartswith=query, then=Value(1)),
                    default=Value(2),
                    output_field=IntegerField()
                )
            )
            .order_by('rank', 'title')
            .values_list('title', flat=True)
            .distinct()[:10]
        )

        suggestions = list(suggestions_qs)

        # Cache suggestions for 3 minutes (180 seconds)
        cache.set(cache_key, suggestions, timeout=180)

        return Response(
            {
                'query': query,
                'suggestions': suggestions,
                'count': len(suggestions),
                'cached': False
            },
            status=status.HTTP_200_OK
        )
