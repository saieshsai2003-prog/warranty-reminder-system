from django.urls import path

from . import views

app_name = 'warranties'

urlpatterns = [
    path('', views.warranty_list_view, name='warranty_list'),
    path('<int:pk>/edit/', views.warranty_update_view, name='warranty_update'),
]
