from django.urls import path, include

BASE_PATH = 'api/v1'

api_v1 = [
    path("", include('api.legal_pages.urls')),
    path(f"{BASE_PATH}/user/", include('api.v1.user.urls')),
]