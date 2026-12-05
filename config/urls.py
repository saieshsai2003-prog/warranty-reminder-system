"""Root URL configuration for Warranty Reminder System."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('warranties/', include('warranties.urls')),
    path('reminders/', include('reminders.urls')),
    path('', include('products.urls')),
]
