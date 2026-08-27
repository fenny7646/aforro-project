from django.urls import path
from .views import StoreListView, StoreDetailView, StoreInventoryListView
from apps.orders.views import StoreOrdersListView

urlpatterns = [
    path('', StoreListView.as_view(), name='store-list'),
    path('<int:pk>/', StoreDetailView.as_view(), name='store-detail'),
    path('<int:store_id>/inventory/', StoreInventoryListView.as_view(), name='store-inventory'),
    path('<int:store_id>/orders/', StoreOrdersListView.as_view(), name='store-orders'),
]
