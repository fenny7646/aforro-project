from django.urls import path
from .views import ProductSearchView, AutocompleteSuggestView

urlpatterns = [
    path('products/', ProductSearchView.as_view(), name='search-products'),
    path('suggest/', AutocompleteSuggestView.as_view(), name='search-suggest'),
]
