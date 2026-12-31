from django.urls import path

from .import views

app_name = "bookings"

urlpatterns = [
    path("", views.my_bookings, name="list"),
    path("new/", views.create_booking, name="create"),
    path("<int:pk>/", views.booking_details, name="detail"),
]
