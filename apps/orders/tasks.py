import logging
from celery import shared_task
from django.db.models import Sum, Count, Q

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=5)
def send_order_confirmation(self, order_id: int):
    """
    Asynchronous Celery task to send order confirmation.
    Simulates sending emails / push notifications to customers and stores.
    """
    from apps.orders.models import Order

    try:
        order = Order.objects.select_related('store').prefetch_related('items__product').get(pk=order_id)
        items_summary = [
            f"{item.quantity_requested}x {item.product.title}"
            for item in order.items.all()
        ]
        logger.info(
            f"[Celery Task] Order Confirmation sent for Order #{order.id} | "
            f"Store: {order.store.name} | Status: {order.status} | "
            f"Items: {', '.join(items_summary)}"
        )
        return {
            'order_id': order.id,
            'status': order.status,
            'store_id': order.store_id,
            'message': f"Order #{order.id} confirmation processed successfully."
        }
    except Order.DoesNotExist:
        logger.error(f"[Celery Task] Order #{order_id} not found.")
        return {'error': f"Order #{order_id} not found."}
    except Exception as exc:
        logger.error(f"[Celery Task] Error sending order confirmation for Order #{order_id}: {exc}")
        raise self.retry(exc=exc)


@shared_task
def generate_daily_inventory_summary(store_id: int = None):
    """
    Asynchronous periodic Celery task to generate daily inventory summaries.
    Aggregates SKU counts, total stock units, and low-stock warnings.
    """
    from apps.stores.models import Store, Inventory

    stores = Store.objects.filter(pk=store_id) if store_id else Store.objects.all()
    summaries = []

    for store in stores:
        total_skus = Inventory.objects.filter(store=store).count()
        total_units = Inventory.objects.filter(store=store).aggregate(
            total=Sum('quantity')
        )['total'] or 0
        low_stock_count = Inventory.objects.filter(store=store, quantity__lte=10).count()
        out_of_stock_count = Inventory.objects.filter(store=store, quantity=0).count()

        summary = {
            'store_id': store.id,
            'store_name': store.name,
            'total_skus': total_skus,
            'total_units': total_units,
            'low_stock_skus': low_stock_count,
            'out_of_stock_skus': out_of_stock_count,
        }
        summaries.append(summary)
        logger.info(f"[Celery Periodic Task] Daily Summary for Store '{store.name}': {summary}")

    return summaries


@shared_task
def preprocess_products_for_search():
    """
    Asynchronous task to preprocess and warm popular product search caches.
    """
    from apps.products.models import Product
    from django.core.cache import cache
    from core.utils import get_autocomplete_cache_key

    # Pre-cache top 50 products prefix suggestions
    top_products = Product.objects.all()[:100]
    for prod in top_products:
        prefix = prod.title[:3].lower()
        if len(prefix) >= 3:
            cache_key = get_autocomplete_cache_key(prefix)
            matches = list(
                Product.objects.filter(title__icontains=prefix)
                .values_list('title', flat=True)[:10]
            )
            cache.set(cache_key, matches, timeout=600)

    logger.info("[Celery Task] Preprocessed search suggestions cache.")
    return {'status': 'completed', 'cached_products': len(top_products)}
