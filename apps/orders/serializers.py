from rest_framework import serializers
from .models import Order, OrderItem
from apps.products.models import Product
from apps.stores.models import Store


class OrderItemInputSerializer(serializers.Serializer):
    """Input serializer for an item in order creation."""
    product_id = serializers.IntegerField(min_value=1)
    quantity_requested = serializers.IntegerField(min_value=1)


class OrderCreateSerializer(serializers.Serializer):
    """Input serializer for POST /orders/ endpoint."""
    store_id = serializers.IntegerField(min_value=1)
    items = OrderItemInputSerializer(many=True, allow_empty=False)

    def validate_store_id(self, value):
        if not Store.objects.filter(pk=value).exists():
            raise serializers.ValidationError(f"Store with id {value} does not exist.")
        return value

    def validate_items(self, items):
        if not items:
            raise serializers.ValidationError("At least one item must be provided.")
        
        # Check duplicate product IDs in the request
        product_ids = [item['product_id'] for item in items]
        if len(product_ids) != len(set(product_ids)):
            raise serializers.ValidationError("Duplicate product_id found in items payload.")
        
        # Validate that all products exist
        existing_count = Product.objects.filter(id__in=product_ids).count()
        if existing_count != len(product_ids):
            raise serializers.ValidationError("One or more product_ids do not exist.")

        return items


class OrderItemResponseSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField(source='product.id', read_only=True)
    product_title = serializers.CharField(source='product.title', read_only=True)
    price = serializers.DecimalField(
        source='product.price',
        max_digits=10,
        decimal_places=2,
        read_only=True
    )

    class Meta:
        model = OrderItem
        fields = [
            'id',
            'product_id',
            'product_title',
            'price',
            'quantity_requested',
        ]


class OrderResponseSerializer(serializers.ModelSerializer):
    store_name = serializers.CharField(source='store.name', read_only=True)
    items = OrderItemResponseSerializer(many=True, read_only=True)
    total_items = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = Order
        fields = [
            'id',
            'store',
            'store_name',
            'status',
            'created_at',
            'items',
            'total_items',
        ]


class StoreOrderListItemSerializer(serializers.ModelSerializer):
    """
    Serializer for Store Orders Listing (GET /stores/<store_id>/orders/)
    Requirement 1.3:
    - order ID
    - status
    - created_at
    - total number of items
    """
    order_id = serializers.IntegerField(source='id', read_only=True)
    total_number_of_items = serializers.IntegerField(read_only=True)

    class Meta:
        model = Order
        fields = [
            'order_id',
            'status',
            'created_at',
            'total_number_of_items',
        ]
