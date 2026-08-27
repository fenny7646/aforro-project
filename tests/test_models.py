import pytest
from decimal import Decimal
from django.db.utils import IntegrityError
from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory
from apps.orders.models import Order, OrderItem


@pytest.mark.django_db
class TestModels:
    def test_category_creation(self):
        category = Category.objects.create(name="Beverages")
        assert category.name == "Beverages"
        assert str(category) == "Beverages"

    def test_product_creation(self):
        category = Category.objects.create(name="Snacks")
        product = Product.objects.create(
            title="Potato Chips",
            description="Crispy salted chips",
            price=Decimal("2.99"),
            category=category
        )
        assert product.title == "Potato Chips"
        assert product.price == Decimal("2.99")
        assert product.category == category
        assert "Potato Chips" in str(product)

    def test_store_creation(self):
        store = Store.objects.create(name="Downtown Hub", location="123 Main St")
        assert store.name == "Downtown Hub"
        assert store.location == "123 Main St"

    def test_inventory_unique_constraint(self):
        category = Category.objects.create(name="Dairy")
        product = Product.objects.create(
            title="Fresh Milk",
            price=Decimal("3.50"),
            category=category
        )
        store = Store.objects.create(name="Eastside Store", location="456 East Ave")

        Inventory.objects.create(store=store, product=product, quantity=50)

        # Attempting to create duplicate inventory for same store & product should fail
        with pytest.raises(IntegrityError):
            Inventory.objects.create(store=store, product=product, quantity=20)

    def test_order_creation_and_status(self):
        store = Store.objects.create(name="Central Store", location="789 Central Ave")
        order = Order.objects.create(store=store, status=Order.STATUS_PENDING)
        assert order.status == Order.STATUS_PENDING
        assert order.store == store

        category = Category.objects.create(name="Bakery")
        product = Product.objects.create(
            title="Sourdough Bread",
            price=Decimal("4.00"),
            category=category
        )
        order_item = OrderItem.objects.create(
            order=order,
            product=product,
            quantity_requested=3
        )
        assert order_item.quantity_requested == 3
        assert order.items.count() == 1
