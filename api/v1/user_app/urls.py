from django.urls import path

# CUSTOM APP LOAD
from . import views


urlpatterns = [
    
    # USER PROFILE APIS
    path('profile/<str:profile_id>/', views.UserProfileRetrieveUpdateView.as_view(), name='user-profile-retrieve-update'),
    
    path('profile/list/', views.ListUserProfilesView.as_view(), name='list_profiles'),
    
    path('image/upload/', views.ImageUploadView.as_view(), name='user-profile-image-upload'),
    path('image/<str:image_id>/', views.ImageView.as_view(), name='user-profile-image-upload'),

    # Search city details
    path('city/search/', views.SearchAPI.as_view(), name='city-search'),
]

