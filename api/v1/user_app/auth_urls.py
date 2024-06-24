from django.urls import path

# CUSTOM APP LOAD
from . import views


urlpatterns = [
    # User authentication and authorization
    path('auth/login/', views.UserLoginView.as_view(), name='auth-login'),
    path('auth/resend-otp/', views.ResendOTPView.as_view(), name='auth-resend-otp'),
    path('auth/verify-otp/', views.VerifyOTPView.as_view(), name='auth-verify-otp'),
    path('logout/', views.LogoutView.as_view(), name='logout'),


    # User profile email verification
    path('auth/email/verify/<str:profile_id>/', views.EmailUpdateView.as_view(), name='verify-email'),
    path('auth/verify-email-otp/<str:profile_id>/', views.VerifyEmailOTPView.as_view(), name='verify-email-otp'),
]

