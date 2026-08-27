import logging
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from core.utils import (
    invalidate_store_inventory_cache,
    invalidate_autocomplete_cache,
    invalidate_all_inventory_caches,
)

logger = logging.getLogger(__name__)


@receiver([post_save, post_delete], sender='stores.Inventory')
def on_inventory_changed(sender, instance, **kwargs):
    """Invalidate store inventory cache when an inventory item changes."""
    if instance and instance.store_id:
        invalidate_store_inventory_cache(instance.store_id)
        logger.info(f"Invalidated inventory cache for store_id={instance.store_id}")


@receiver([post_save, post_delete], sender='products.Product')
def on_product_changed(sender, instance, **kwargs):
    """Invalidate autocomplete and inventory caches when product is created/modified/deleted."""
    invalidate_autocomplete_cache()
    invalidate_all_inventory_caches()
    logger.info("Invalidated autocomplete and inventory caches due to product change")


@receiver([post_save, post_delete], sender='products.Category')
def on_category_changed(sender, instance, **kwargs):
    """Invalidate caches when category is modified."""
    invalidate_all_inventory_caches()
    invalidate_autocomplete_cache()
