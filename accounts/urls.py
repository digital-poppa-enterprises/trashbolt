from django.urls import path
from django.contrib.auth import views as auth_views

from . import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='accounts:login'), name='logout'),
    path('signup/', views.signup, name='signup'),
    path('verify-email/', views.verify_email, name='otp'),
    path('resend-code/', views.resend_code, name='otp_resend'),
]
