from rest_framework import serializers
from apps.products.models import Product


class ProductSearchResultSerializer(serializers.ModelSerializer):
    """
    Serializer for product search results.
    Includes category name and optional store inventory quantity.
    """
    category_name = serializers.CharField(source='category.name', read_only=True)
    store_inventory_quantity = serializers.IntegerField(
        read_only=True,
        required=False,
        allow_null=True
    )

    class Meta:
        model = Product
        fields = [
            'id',
            'title',
            'description',
            'price',
            'category_name',
            'store_inventory_quantity',
        ]


class AutocompleteResponseSerializer(serializers.Serializer):
    """Serializer for autocomplete suggest response."""
    query = serializers.CharField()
    suggestions = serializers.ListField(child=serializers.CharField())
    count = serializers.IntegerField()
