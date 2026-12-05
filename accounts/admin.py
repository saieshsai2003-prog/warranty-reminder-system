from django.contrib import admin

from .models import UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone_number', 'location', 'email_reminders_enabled', 'updated_at')
    search_fields = ('user__username', 'user__email', 'phone_number', 'location')
    list_filter = ('email_reminders_enabled',)
