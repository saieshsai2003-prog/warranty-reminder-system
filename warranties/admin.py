from django.contrib import admin

from .models import Warranty


@admin.register(Warranty)
class WarrantyAdmin(admin.ModelAdmin):
    list_display = ('product', 'duration_months', 'start_date', 'expiry_date', 'status_label')
    list_filter = ('expiry_date', 'start_date')
    search_fields = ('product__name', 'product__brand', 'warranty_provider')
