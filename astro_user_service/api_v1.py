from django.urls import path, include

BASE_PATH = 'api/v1/user'

api_v1 = [
    path("", include('api.version.urls')),
    path(f"{BASE_PATH}/", include('api.legal_pages_app.urls')),
    path(f"{BASE_PATH}/", include('api.v1.user_app.auth_urls')),
    path(f"{BASE_PATH}/", include('api.v1.user_app.urls')),
]