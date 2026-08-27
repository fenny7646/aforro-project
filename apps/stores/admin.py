from django.contrib import admin
from .models import Store, Inventory


class InventoryInline(admin.TabularInline):
    model = Inventory
    extra = 1
    raw_id_fields = ('product',)


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'location')
    search_fields = ('name', 'location')
    inlines = [InventoryInline]


@admin.register(Inventory)
class InventoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'store', 'product', 'quantity')
    list_filter = ('store',)
    search_fields = ('product__title', 'store__name')
    raw_id_fields = ('store', 'product')
    select_related = ('store', 'product')
