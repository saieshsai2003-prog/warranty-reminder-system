from django.contrib.auth.decorators import login_required
from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.register_view, name='register'),
    path('login/', views.CustomLoginView.as_view(), name='login'),
    path('logout/', views.CustomLogoutView.as_view(), name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('profile/avatar/', views.serve_avatar_view, name='avatar'),
    path(
        'password-change/',
        login_required(views.CustomPasswordChangeView.as_view()),
        name='password_change',
    ),
]
