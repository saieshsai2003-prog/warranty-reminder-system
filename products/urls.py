from django.urls import path

from . import views

app_name = 'products'

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path('products/', views.product_list_view, name='product_list'),
    path('products/add/', views.product_create_view, name='product_create'),
    path('products/<int:pk>/', views.product_detail_view, name='product_detail'),
    path('products/<int:pk>/edit/', views.product_update_view, name='product_update'),
    path('products/<int:pk>/delete/', views.product_delete_view, name='product_delete'),
    path(
        'products/<int:pk>/files/<str:doc_type>/',
        views.serve_product_file_view,
        name='serve_file',
    ),
]
