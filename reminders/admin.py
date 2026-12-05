from django.contrib import admin

from .models import ReminderNotification


@admin.register(ReminderNotification)
class ReminderNotificationAdmin(admin.ModelAdmin):
    list_display = (
        'product',
        'user',
        'interval_days',
        'target_expiry_date',
        'status',
        'email_status',
        'email_sent_at',
    )
    list_filter = ('interval_days', 'status', 'email_status')
    search_fields = ('product__name', 'user__username', 'title')
