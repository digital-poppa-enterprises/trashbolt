from django.urls import path

from . import views

app_name = "mytrashbolt"

urlpatterns = [
    path("", views.profile, name="profile"),
    path("addresses/add/", views.add_address, name="address_add"),
    path("addresses/<int:pk>/edit/", views.edit_address, name="address_edit"),
    path("addresses/<int:pk>/delete/", views.delete_address, name="address_delete"),
]