from django.db import models


class Category(models.Model):
    """Category model representing product categorization."""
    name = models.CharField(max_length=255, unique=True, db_index=True)

    class Meta:
        verbose_name = 'Category'
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class Product(models.Model):
    """Product model containing catalog product information."""
    title = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True, default='')
    price = models.DecimalField(max_digits=10, decimal_places=2, db_index=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name='products',
        db_index=True
    )

    class Meta:
        verbose_name = 'Product'
        verbose_name_plural = 'Products'
        ordering = ['-id']
        indexes = [
            models.Index(fields=['title']),
            models.Index(fields=['price']),
        ]

    def __str__(self):
        return f"{self.title} (${self.price})"
