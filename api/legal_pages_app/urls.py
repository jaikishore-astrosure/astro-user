from django.urls import path
from .views import legal_pages_views, social_facebook_views
# CUSTOM APP LOAD


urlpatterns = [
    path('social/terms-and-conditions/', legal_pages_views.TermsAndConditionsView.as_view(), name='terms-and-conditions'),
    path('social/privacy-policy/', legal_pages_views.PrivacyPolicyView.as_view(), name='privacy-policy'),
    path('social/deletion-policy/', legal_pages_views.DeletionPolicyView.as_view(), name='deletion-policy'),
    path('social/data-usage/', legal_pages_views.DataUsageView.as_view(), name='data-usage'),
    
    # SOCIAL CALLBACK APIS 
    path('facebook/callback/', social_facebook_views.FacebookCallbackView.as_view(), name='facebook-callback'),
    
    # SOCIAL DATA DELETION APIS
    path('facebook/data-deletion/', social_facebook_views.FacebookDataDeletionView.as_view(), name='facebook-data-deletion'),
    
]

