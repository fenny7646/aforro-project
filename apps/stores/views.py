from django.core.cache import cache
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from django.shortcuts import get_object_or_404

from core.utils import get_inventory_cache_key
from .models import Store, Inventory
from .serializers import StoreSerializer, StoreInventoryItemSerializer


class StoreListView(generics.ListCreateAPIView):
    """List and create stores."""
    queryset = Store.objects.all().order_by('name')
    serializer_class = StoreSerializer
    permission_classes = [AllowAny]


class StoreDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a store."""
    queryset = Store.objects.all()
    serializer_class = StoreSerializer
    permission_classes = [AllowAny]


class StoreInventoryListView(APIView):
    """
    Endpoint: GET /stores/<store_id>/inventory/
    Returns inventory items for a specific store sorted alphabetically by product title.
    Includes Redis caching and zero N+1 queries.
    """
    permission_classes = [AllowAny]

    def get(self, request, store_id: int):
        # Validate that store exists
        store = get_object_or_404(Store, pk=store_id)

        cache_key = get_inventory_cache_key(store_id)
        cached_data = cache.get(cache_key)

        if cached_data is not None:
            return Response({
                'store_id': store.id,
                'store_name': store.name,
                'cached': True,
                'inventory': cached_data
            }, status=status.HTTP_200_OK)

        # Efficient query with select_related for product and category to eliminate N+1 issues
        inventory_queryset = (
            Inventory.objects.filter(store_id=store_id)
            .select_related('product', 'product__category')
            .order_by('product__title')
        )

        serializer = StoreInventoryItemSerializer(inventory_queryset, many=True)
        data = serializer.data

        # Cache response for 5 minutes (300 seconds)
        cache.set(cache_key, data, timeout=300)

        return Response({
            'store_id': store.id,
            'store_name': store.name,
            'cached': False,
            'inventory': data
        }, status=status.HTTP_200_OK)
