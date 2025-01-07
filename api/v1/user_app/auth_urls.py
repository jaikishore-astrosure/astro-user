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
    path('auth/email/verify/', views.EmailUpdateView.as_view(), name='verify-email'),
    path('auth/mobile/verify/', views.MobileUpdateView.as_view(), name='verify-mobile'),
    path('auth/verify-email-otp/', views.VerifyEmailOTPView.as_view(), name='verify-email-otp'),
    path('auth/verify-mobile-otp/', views.VerifyMobileOTPView.as_view(), name='verify-mobile-otp'),
    
    path('auth/delete-account/', views.DeleteAccountView.as_view(), name='delete-account'),
]

