from django.urls import path

# CUSTOM APP LOAD
from . import views


urlpatterns = [
    
    path('subscription/details/', views.SubscriptionDetailsView.as_view(), name='subscription-details')
    
    
]

