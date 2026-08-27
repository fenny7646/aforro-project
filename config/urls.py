"""
URL configuration for aforro project.
"""
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),

    # Order Creation: POST /orders/
    path('orders/', include('apps.orders.urls')),

    # Store Routes:
    # GET /stores/<store_id>/orders/
    # GET /stores/<store_id>/inventory/
    path('stores/', include('apps.stores.urls')),

    # Search & Autocomplete Routes:
    # GET /api/search/products/
    # GET /api/search/suggest/
    path('api/search/', include('apps.search.urls')),
    
    # Products API
    path('api/products/', include('apps.products.urls')),
]
