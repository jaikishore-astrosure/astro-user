from django.urls import path, include

BASE_PATH = 'user/api/v1'

api_v1 = [
    path("", include('api.version.urls')),
    path("", include('api.legal_pages_app.urls')),
    path(f"{BASE_PATH}/", include('api.v1.user_app.auth_urls')),
    path(f"{BASE_PATH}/", include('api.v1.user_app.urls')),
]