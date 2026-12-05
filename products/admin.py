from django.contrib import admin

from warranties.models import Warranty

from .models import Product


class WarrantyInline(admin.StackedInline):
    model = Warranty
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'brand', 'category', 'user', 'purchase_date', 'created_at')
    list_filter = ('category', 'brand', 'purchase_date')
    search_fields = ('name', 'brand', 'model_number', 'serial_number', 'user__username')
    inlines = [WarrantyInline]
