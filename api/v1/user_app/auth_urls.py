from django.urls import path

# CUSTOM APP LOAD
from . import views


urlpatterns = [
    path('auth/login/', views.UserLoginView.as_view(), name='auth-login'),
    path('auth/resend-otp/', views.ResendOTPView.as_view(), name='auth-resend-otp'),
    path('auth/verify-otp/', views.VerifyOTPView.as_view(), name='auth-verify-otp'),
    path('auth/email/verify/', views.EmailUpdateView.as_view(), name='verify-email'),
    path('auth/verify-email-otp/', views.VerifyEmailOTPView.as_view(), name='verify-email-otp'),
]

