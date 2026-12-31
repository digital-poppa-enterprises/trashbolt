from django.urls import path
from . import views

app_name = "payments"

urlpatterns = [
    path("review/<int:booking_id>/", views.review, name="review"),
    path("initialize/<int:booking_id>/", views.initialize, name="initialize"),
    path("result/", views.result, name="result"),
    path("webhooks/paystack/", views.webhook, name="webhook-paystack"),
]