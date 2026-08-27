import pytest
from decimal import Decimal
from django.urls import reverse
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework import status

from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def search_data():
    cat_tech = Category.objects.create(name="Electronics")
    cat_food = Category.objects.create(name="Groceries")

    store1 = Store.objects.create(name="City Center Store", location="Main Square")
    store2 = Store.objects.create(name="Suburban Store", location="Outer Road")

    p1 = Product.objects.create(
        title="Apple iPhone 15 Pro",
        description="Flagship smartphone with titanium finish",
        price=Decimal("999.00"),
        category=cat_tech
    )
    p2 = Product.objects.create(
        title="Apple MacBook Air",
        description="Lightweight laptop with M2 chip",
        price=Decimal("1199.00"),
        category=cat_tech
    )
    p3 = Product.objects.create(
        title="Red Apple Honeycrisp",
        description="Fresh sweet and crisp fruit",
        price=Decimal("2.99"),
        category=cat_food
    )
    p4 = Product.objects.create(
        title="Pineapple Fresh",
        description="Tropical juicy pineapple",
        price=Decimal("4.50"),
        category=cat_food
    )

    # Store 1 inventory
    Inventory.objects.create(store=store1, product=p1, quantity=15)
    Inventory.objects.create(store=store1, product=p3, quantity=0)  # out of stock

    # Store 2 inventory
    Inventory.objects.create(store=store2, product=p2, quantity=8)
    Inventory.objects.create(store=store2, product=p4, quantity=20)

    return {
        'cat_tech': cat_tech,
        'cat_food': cat_food,
        'store1': store1,
        'store2': store2,
        'products': [p1, p2, p3, p4]
    }


@pytest.mark.django_db
class TestSearchAndAutocomplete:
    def test_product_search_keyword(self, api_client, search_data):
        url = reverse('search-products')
        response = api_client.get(url, {'q': 'Apple'})

        assert response.status_code == status.HTTP_200_OK
        results = response.data['results']
        titles = [item['title'] for item in results]
        assert "Apple iPhone 15 Pro" in titles
        assert "Apple MacBook Air" in titles
        assert "Red Apple Honeycrisp" in titles
        assert "Pineapple Fresh" in titles  # contains apple

    def test_product_search_filters_and_store_inventory(self, api_client, search_data):
        url = reverse('search-products')
        store1 = search_data['store1']

        # Filter by store_id and in_stock=True
        response = api_client.get(url, {'store_id': store1.id, 'in_stock': 'true'})
        assert response.status_code == status.HTTP_200_OK
        results = response.data['results']

        assert len(results) == 1
        assert results[0]['title'] == "Apple iPhone 15 Pro"
        assert results[0]['store_inventory_quantity'] == 15

    def test_product_search_price_range_and_sort(self, api_client, search_data):
        url = reverse('search-products')
        response = api_client.get(url, {'min_price': '3.00', 'max_price': '1000.00', 'sort': 'price_asc'})

        assert response.status_code == status.HTTP_200_OK
        results = response.data['results']
        prices = [float(item['price']) for item in results]
        assert prices == sorted(prices)

    def test_autocomplete_minimum_characters(self, api_client):
        url = reverse('search-suggest')
        response = api_client.get(url, {'q': 'ap'})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'Minimum 3 characters' in response.data['error']

    def test_autocomplete_prefix_ranking_priority(self, api_client, search_data):
        url = reverse('search-suggest')
        response = api_client.get(url, {'q': 'app'})

        assert response.status_code == status.HTTP_200_OK
        suggestions = response.data['suggestions']

        # "Apple..." (prefix) must appear before "Pineapple Fresh" and "Red Apple..."
        assert len(suggestions) >= 3
        # Prefix items start with App/app
        assert suggestions[0].lower().startswith('app')
        assert suggestions[1].lower().startswith('app')
        # Non-prefix items appear later
        assert "Pineapple Fresh" in suggestions
        assert "Red Apple Honeycrisp" in suggestions
