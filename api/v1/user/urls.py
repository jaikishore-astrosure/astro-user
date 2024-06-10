from django.urls import path
from . import views
# CUSTOM APP LOAD


urlpatterns = [
    path('auth/login/', views.UserLoginView.as_view(), name='auth-login'),
    path('auth/resend-otp/', views.ResendOTPView.as_view(), name='auth-resend-otp'),
    path('auth/verify-otp/', views.VerifyOTPView.as_view(), name='auth-verify-otp'),
]

urlpatterns += [
    path('api/user-profile/<str:user_id>/', views.UserProfileRetrieveUpdateView.as_view(), name='user-profile-retrieve-update'),

]

