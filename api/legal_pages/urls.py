from django.urls import path
from . import views
# CUSTOM APP LOAD


urlpatterns = [
    path('terms-and-conditions/', views.terms_and_conditions, name='terms_and_conditions'),
    path('privacy-policy/', views.privacy_policy, name='privacy_policy'),
    path('data-deletion/', views.deletion_policy, name='data_deletion'),
    path('deletion/', views.DataDeletion.as_view(), name='deletion'),
    path('data-usage/', views.data_usage, name='data_usage'),
]

