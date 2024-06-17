from django.urls import path

# CUSTOM APP LOAD
from . import views


urlpatterns = [
    
    # USER PROFILE APIS
    path('profile/', views.UserProfileRetrieveUpdateView.as_view(), name='user-profile-retrieve-update'),

]

