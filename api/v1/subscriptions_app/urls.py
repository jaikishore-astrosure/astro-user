from django.urls import path

# CUSTOM APP LOAD
from . import views


urlpatterns = [
    
    path('subscription/current', views.CurrentSubscriptionView.as_view(), name='current-subscription')
    
    
]

