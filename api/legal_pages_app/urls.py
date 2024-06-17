from django.urls import path
from .views import legal_pages_views, social_facebook_views
# CUSTOM APP LOAD


urlpatterns = [
    path('terms-and-conditions/', legal_pages_views.terms_and_conditions, name='terms_and_conditions'),
    path('privacy-policy/', legal_pages_views.privacy_policy, name='privacy_policy'),
    path('data-deletion/', legal_pages_views.deletion_policy, name='data_deletion'),
    path('data-usage/', legal_pages_views.data_usage, name='data_usage'),
    
    # SOCIAL CALLBACK APIS 
    path('facebook/callback/', social_facebook_views.FacebookCallbackView.as_view(), name='facebook-callback'),
    
    # SOCIAL DATA DELETION APIS
    path('facebook/data-deletion/', social_facebook_views.FacebookDataDeletionView.as_view(), name='facebook-data-deletion'),
    
]

