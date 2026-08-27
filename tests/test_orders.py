import pytest
from unittest.mock import patch
from decimal import Decimal
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status

from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory
from apps.orders.models import Order


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def setup_data():
    category = Category.objects.create(name="Beverages")
    product_a = Product.objects.create(
        title="Orange Juice 1L",
        price=Decimal("4.50"),
        category=category
    )
    product_b = Product.objects.create(
        title="Apple Juice 1L",
        price=Decimal("3.99"),
        category=category
    )
    store = Store.objects.create(name="Downtown Hub", location="100 Main St")

    inv_a = Inventory.objects.create(store=store, product=product_a, quantity=10)
    inv_b = Inventory.objects.create(store=store, product=product_b, quantity=5)

    return {
        'store': store,
        'product_a': product_a,
        'product_b': product_b,
        'inv_a': inv_a,
        'inv_b': inv_b,
    }


@pytest.mark.django_db
class TestOrderOperations:
    @patch('apps.orders.tasks.send_order_confirmation.delay')
    def test_order_creation_success_confirmed(self, mock_celery_task, api_client, setup_data):
        store = setup_data['store']
        prod_a = setup_data['product_a']
        prod_b = setup_data['product_b']

        payload = {
            "store_id": store.id,
            "items": [
                {"product_id": prod_a.id, "quantity_requested": 4},
                {"product_id": prod_b.id, "quantity_requested": 2},
            ]
        }

        url = reverse('create-order')
        response = api_client.post(url, payload, format='json')

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data['status'] == Order.STATUS_CONFIRMED
        assert len(response.data['items']) == 2

        # Check stock deduction
        setup_data['inv_a'].refresh_from_db()
        setup_data['inv_b'].refresh_from_db()
        assert setup_data['inv_a'].quantity == 6  # 10 - 4
        assert setup_data['inv_b'].quantity == 3  # 5 - 2

    def test_order_creation_insufficient_stock_rejected(self, api_client, setup_data):
        store = setup_data['store']
        prod_a = setup_data['product_a']
        prod_b = setup_data['product_b']

        # Request more than available for product_b (available is 5, requested is 10)
        payload = {
            "store_id": store.id,
            "items": [
                {"product_id": prod_a.id, "quantity_requested": 2},
                {"product_id": prod_b.id, "quantity_requested": 10},
            ]
        }

        url = reverse('create-order')
        response = api_client.post(url, payload, format='json')

        assert response.status_code == status.HTTP_200_OK
        assert response.data['status'] == Order.STATUS_REJECTED

        # Stock must NOT be deducted
        setup_data['inv_a'].refresh_from_db()
        setup_data['inv_b'].refresh_from_db()
        assert setup_data['inv_a'].quantity == 10
        assert setup_data['inv_b'].quantity == 5

    def test_store_orders_listing(self, api_client, setup_data):
        store = setup_data['store']
        prod_a = setup_data['product_a']

        # Create two orders
        api_client.post(reverse('create-order'), {
            "store_id": store.id,
            "items": [{"product_id": prod_a.id, "quantity_requested": 2}]
        }, format='json')

        api_client.post(reverse('create-order'), {
            "store_id": store.id,
            "items": [{"product_id": prod_a.id, "quantity_requested": 3}]
        }, format='json')

        url = reverse('store-orders', kwargs={'store_id': store.id})
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data['store_id'] == store.id
        assert len(response.data['orders']) == 2
        # Check total number of items annotation
        assert response.data['orders'][0]['total_number_of_items'] == 3
        assert response.data['orders'][1]['total_number_of_items'] == 2
