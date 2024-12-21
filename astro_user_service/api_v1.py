from django.urls import path, include

from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

BASE_PATH = 'api/v1/user'

schema_view = get_schema_view(
    openapi.Info(
      title="AstroKure Test API",
      default_version='v1',
      description="This API specification outlines the endpoints and functionality of the AstroKure Project API, which is designed for astrology-related functionalities.",
      terms_of_service="https://www.astrokure.com/terms/",
      contact=openapi.Contact(email="contact@astrokure.com"),
      license=openapi.License(name="MIT License"),
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)

api_v1 = [
    
    path(f'{BASE_PATH}/swagger/schema/download/', SpectacularAPIView.as_view(), name='schema'),
    path(f'{BASE_PATH}/swagger/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path(f'{BASE_PATH}/swagger/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc-ui'),
    
    path(f"{BASE_PATH}/", include('api.version.urls')),
    path(f"{BASE_PATH}/", include('api.legal_pages_app.urls')),
    path(f"{BASE_PATH}/", include('api.v1.user_app.auth_urls')),
    path(f"{BASE_PATH}/", include('api.v1.user_app.urls')),
    path(f"{BASE_PATH}/", include('api.v1.user_app.chatbot_urls')),
    path(f"{BASE_PATH}/", include('api.v1.subscriptions_app.urls')),
]
