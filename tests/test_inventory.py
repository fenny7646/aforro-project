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


@pytest.mark.django_db
class TestInventoryListing:
    def test_store_inventory_listing_and_sorting(self, api_client):
        category = Category.objects.create(name="Dairy")
        store = Store.objects.create(name="Central Store", location="Downtown")

        prod_z = Product.objects.create(title="Zucchini Bread", price=Decimal("5.00"), category=category)
        prod_a = Product.objects.create(title="Almond Milk", price=Decimal("3.50"), category=category)
        prod_m = Product.objects.create(title="Mozzarella Cheese", price=Decimal("4.20"), category=category)

        Inventory.objects.create(store=store, product=prod_z, quantity=15)
        Inventory.objects.create(store=store, product=prod_a, quantity=25)
        Inventory.objects.create(store=store, product=prod_m, quantity=30)

        url = reverse('store-inventory', kwargs={'store_id': store.id})
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data['store_id'] == store.id
        assert response.data['cached'] is False

        items = response.data['inventory']
        assert len(items) == 3

        # Alphabetical sorting verification
        assert items[0]['product_title'] == "Almond Milk"
        assert items[0]['quantity'] == 25
        assert items[0]['category_name'] == "Dairy"
        assert items[1]['product_title'] == "Mozzarella Cheese"
        assert items[2]['product_title'] == "Zucchini Bread"

        # Second call should be served from cache
        second_response = api_client.get(url)
        assert second_response.status_code == status.HTTP_200_OK
        assert second_response.data['cached'] is True

    def test_inventory_cache_invalidation_on_update(self, api_client):
        category = Category.objects.create(name="Beverages")
        store = Store.objects.create(name="Uptown Store", location="Uptown")
        prod = Product.objects.create(title="Green Tea", price=Decimal("2.50"), category=category)
        inv = Inventory.objects.create(store=store, product=prod, quantity=50)

        url = reverse('store-inventory', kwargs={'store_id': store.id})
        res1 = api_client.get(url)
        assert res1.data['cached'] is False

        # Modifying inventory quantity triggers signal invalidation
        inv.quantity = 40
        inv.save()

        # Next call should re-fetch and not be stale cached
        res2 = api_client.get(url)
        assert res2.data['cached'] is False
        assert res2.data['inventory'][0]['quantity'] == 40
