from django.urls import path

# CUSTOM APP LOAD
from . import views


urlpatterns = [
    
    # USER PROFILE APIS
    path('profile/', views.UserProfileCreateRetrieveUpdateView.as_view(), name='user-profile-create-retrieve-update'),
    
    path('profile/members/', views.ListUserProfilesView.as_view(), name='member-profile-list'),
    
    path('image/upload/', views.ImageUploadView.as_view(), name='user-profile-image-upload'),
    path('image/<str:image_id>/', views.ImageView.as_view(), name='user-profile-image-upload'),

    # Search city details
    path('city/search/', views.SearchAPI.as_view(), name='city-search'),
]

