from django.contrib import admin
from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    raw_id_fields = ('product',)
    readonly_fields = ('product', 'quantity_requested')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'store', 'status', 'created_at')
    list_filter = ('status', 'created_at', 'store')
    search_fields = ('id', 'store__name')
    readonly_fields = ('created_at',)
    inlines = [OrderItemInline]
    ordering = ('-created_at',)


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'product', 'quantity_requested')
    search_fields = ('order__id', 'product__title')
    raw_id_fields = ('order', 'product')
