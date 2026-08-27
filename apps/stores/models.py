from django.db import models
from apps.products.models import Product


class Store(models.Model):
    """Store model representing retail or warehouse locations."""
    name = models.CharField(max_length=255, db_index=True)
    location = models.CharField(max_length=500)

    class Meta:
        verbose_name = 'Store'
        verbose_name_plural = 'Stores'
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.location})"


class Inventory(models.Model):
    """
    Inventory model tracking product stock levels per store.
    Constraint: A store must have at most one inventory row per product.
    """
    store = models.ForeignKey(
        Store,
        on_delete=models.CASCADE,
        related_name='inventories',
        db_index=True
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='inventories',
        db_index=True
    )
    quantity = models.PositiveIntegerField(default=0, db_index=True)

    class Meta:
        verbose_name = 'Inventory'
        verbose_name_plural = 'Inventories'
        constraints = [
            models.UniqueConstraint(
                fields=['store', 'product'],
                name='unique_store_product_inventory'
            )
        ]
        indexes = [
            models.Index(fields=['store', 'product']),
            models.Index(fields=['store', 'quantity']),
        ]
        ordering = ['store', 'product']

    def __str__(self):
        return f"{self.store.name} - {self.product.title}: {self.quantity} in stock"
