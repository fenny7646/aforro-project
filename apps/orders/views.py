from django.db import transaction
from django.db.models import Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

from apps.stores.models import Store, Inventory
from apps.products.models import Product
from .models import Order, OrderItem
from .serializers import (
    OrderCreateSerializer,
    OrderResponseSerializer,
    StoreOrderListItemSerializer,
)
from .tasks import send_order_confirmation


class CreateOrderView(APIView):
    """
    Endpoint: POST /orders/
    Creates a new order with atomic consistency and inventory validation.

    Rules:
    1. Validate product availability for the requested store.
    2. If ANY product has insufficient stock:
       - Order created with REJECTED status.
       - No stock is deducted.
       - Order items are recorded.
    3. If all items have sufficient stock:
       - Deduct stock quantities from inventory.
       - Order marked as CONFIRMED.
       - Trigger async order confirmation notification via Celery.
    4. Entire operation wrapped in transaction.atomic() with select_for_update() locks.
    5. Returns JSON response with order details and final status.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        input_serializer = OrderCreateSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        store_id = input_serializer.validated_data['store_id']
        requested_items = input_serializer.validated_data['items']

        requested_product_ids = [item['product_id'] for item in requested_items]
        product_qty_map = {item['product_id']: item['quantity_requested'] for item in requested_items}

        with transaction.atomic():
            store = Store.objects.get(pk=store_id)

            # Lock matching inventory records for update to eliminate race conditions
            inventories = list(
                Inventory.objects.select_for_update()
                .filter(store_id=store_id, product_id__in=requested_product_ids)
            )
            inventory_map = {inv.product_id: inv for inv in inventories}

            # Check stock availability for every requested product
            all_in_stock = True
            for prod_id, requested_qty in product_qty_map.items():
                inv = inventory_map.get(prod_id)
                if not inv or inv.quantity < requested_qty:
                    all_in_stock = False
                    break

            if all_in_stock:
                # All items have sufficient stock -> Mark CONFIRMED & Deduct Stock
                order = Order.objects.create(
                    store=store,
                    status=Order.STATUS_CONFIRMED
                )

                # Deduct inventory quantities
                for prod_id, requested_qty in product_qty_map.items():
                    inv = inventory_map[prod_id]
                    inv.quantity -= requested_qty
                    inv.save(update_fields=['quantity'])

            else:
                # Insufficient stock for one or more items -> Mark REJECTED & No deduction
                order = Order.objects.create(
                    store=store,
                    status=Order.STATUS_REJECTED
                )

            # Bulk create order items
            order_items = [
                OrderItem(
                    order=order,
                    product_id=prod_id,
                    quantity_requested=qty
                )
                for prod_id, qty in product_qty_map.items()
            ]
            OrderItem.objects.bulk_create(order_items)

            # Trigger asynchronous confirmation task after successful transaction commit
            if order.status == Order.STATUS_CONFIRMED:
                transaction.on_commit(lambda: send_order_confirmation.delay(order.id))

        # Retrieve order with preloaded relations for serialized response
        order_with_relations = (
            Order.objects.select_related('store')
            .prefetch_related('items__product')
            .get(pk=order.id)
        )
        response_serializer = OrderResponseSerializer(order_with_relations)

        response_status = (
            status.HTTP_201_CREATED if order.status == Order.STATUS_CONFIRMED
            else status.HTTP_200_OK
        )
        return Response(response_serializer.data, status=response_status)


class StoreOrdersListView(APIView):
    """
    Endpoint: GET /stores/<store_id>/orders/
    Returns a list of all orders belonging to the specified store:
    - order ID
    - status
    - created_at
    - total number of items
    Sorted by newest first, optimized to avoid N+1 queries.
    """
    permission_classes = [AllowAny]

    def get(self, request, store_id: int):
        store = get_object_or_404(Store, pk=store_id)

        orders_queryset = (
            Order.objects.filter(store_id=store_id)
            .annotate(
                total_number_of_items=Coalesce(
                    Sum('items__quantity_requested'),
                    Value(0)
                )
            )
            .order_by('-created_at')
        )

        serializer = StoreOrderListItemSerializer(orders_queryset, many=True)
        return Response({
            'store_id': store.id,
            'store_name': store.name,
            'orders': serializer.data
        }, status=status.HTTP_200_OK)
