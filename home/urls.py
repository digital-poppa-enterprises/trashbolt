from django.urls import path

from .import views

app_name = "home"

urlpatterns = [
    path("", views.home, name="home"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/mark-all-read/", views.mark_all_notifications_read, name="mark_all_read"),
    path("notifications/<int:pk>/open/", views.open_notification, name="open_notification"),
]
