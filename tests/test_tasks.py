import pytest
from decimal import Decimal
from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory
from apps.orders.models import Order, OrderItem
from apps.orders.tasks import send_order_confirmation, generate_daily_inventory_summary


@pytest.mark.django_db
class TestCeleryTasks:
    def test_send_order_confirmation_task(self):
        category = Category.objects.create(name="Snacks")
        product = Product.objects.create(title="Cookies", price=Decimal("2.50"), category=category)
        store = Store.objects.create(name="Store 1", location="Loc 1")
        order = Order.objects.create(store=store, status=Order.STATUS_CONFIRMED)
        OrderItem.objects.create(order=order, product=product, quantity_requested=2)

        # Call task synchronously for testing
        result = send_order_confirmation(order.id)

        assert result['order_id'] == order.id
        assert result['status'] == Order.STATUS_CONFIRMED
        assert result['store_id'] == store.id

    def test_generate_daily_inventory_summary_task(self):
        category = Category.objects.create(name="Produce")
        store = Store.objects.create(name="Market Hub", location="Center St")
        prod1 = Product.objects.create(title="Tomato", price=Decimal("1.20"), category=category)
        prod2 = Product.objects.create(title="Potato", price=Decimal("0.80"), category=category)

        Inventory.objects.create(store=store, product=prod1, quantity=5)  # low stock (<=10)
        Inventory.objects.create(store=store, product=prod2, quantity=100)

        summaries = generate_daily_inventory_summary(store_id=store.id)

        assert len(summaries) == 1
        summary = summaries[0]
        assert summary['store_id'] == store.id
        assert summary['total_skus'] == 2
        assert summary['total_units'] == 105
        assert summary['low_stock_skus'] == 1
