from django.urls import path

# CUSTOM APP LOAD
from api.version import views


urlpatterns = [
    path('user/', views.HeartBeatView.as_view(), name='system_heartbeat'),
    path('system/tools/version-check/', views.AppAPIVersionView.as_view(), name='version_check_api'),
]

