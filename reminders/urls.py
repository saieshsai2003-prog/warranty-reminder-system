from django.urls import path

from . import views

app_name = 'reminders'

urlpatterns = [
    path('', views.reminder_list_view, name='reminder_list'),
    path('process/', views.reminder_process_now_view, name='process_now'),
    path('mark-all-read/', views.reminder_mark_all_read_view, name='mark_all_read'),
    path('<int:pk>/status/', views.reminder_update_status_view, name='update_status'),
    path('<int:pk>/retry/', views.reminder_retry_email_view, name='retry_email'),
]
