"""
URL configuration for astro_user_service project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path

from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

# CUSTOM APP LOAD
from api.version import views as version_view, urls as version_urls
from .api_v1 import api_v1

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

# AUTH_SWAGGER_URL_PATH = '/admin/login/?next=/swagger/'

urlpatterns = [
    path('user-service/', version_view.HeartBeatView.as_view(), name='system_heartbeat'),
    path('user-service/swagger/schema/download/', SpectacularAPIView.as_view(), name='schema'),
    path('user-service/swagger/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('user-service/swagger/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc-ui'),
    # path('user_service/admin/', admin.site.urls),
] + version_urls.urlpatterns + api_v1

