from django.urls import path

# CUSTOM APP LOAD
from . import views
from .conf_views import SubscriptionMasterAdminAPIView, AppVersionManagementAPIView
from .coupon_views import RedeemCouponAPIView


urlpatterns = [
    
    path('redeem-coupon/', RedeemCouponAPIView.as_view(), name='redeem-coupon'),
    path('profile/bulk/update/', views.BUlkUpdateUserProfileView.as_view(), name='bulk-user-profile-update'),
    
    # USER PROFILE APIS
    path('profile/', views.UserProfileCreateRetrieveUpdateDeleteView.as_view(), name='user-profile-create-retrieve-update'),
    
    path('profile/members/', views.ListUserProfilesView.as_view(), name='member-profile-list'),
    
    path('profile/set-default/', views.SetDefaultProfileView.as_view(), name='profile-set-default'),
    
    path('profile/image/upload/', views.ProfileImageUploadView.as_view(), name='user-profile-image-upload'),

    # Search city details
    path('city/search/', views.SearchAPI.as_view(), name='city-search'),
    path('geo-location/search/', views.GeoLocationSearchAPI.as_view(), name='city-search'),
    path('search/place/details/', views.SearchPlaceDetailsAPI.as_view(), name='search-place-search'),
    
    path('location/search/', views.SearchGeolocationAPIView.as_view(), name='location-search'),
    
    path('update-user-location/', views.UpdateUserLocationAPIView.as_view(), name='user-location-update'),

    # Global banner API
    path('banner-global-config', views.GlobalBannerConfigAPIView.as_view(), name='subscription-details'),

    # Admin endpoints
    path('admin/config/subscription-master/', SubscriptionMasterAdminAPIView.as_view(), name='admin_subscription_master_config'),
    path('admin/config/app-version/', AppVersionManagementAPIView.as_view(), name='admin_app_version_master_config'),
    
    # User Feedback API
    path('feedback/', views.FeedbackAPIView.as_view(), name='user-feedback'),
]

