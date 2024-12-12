from django.urls import path

# CUSTOM APP LOAD
from api.version import views


urlpatterns = [
    path('', views.HeartBeatView.as_view(), name='system_heartbeat'),
    path('system/tools/version-check/', views.AppVersionAPIView.as_view(), name='version_check_api'),
    
    path('sytem/tools/frontend/logging/middleware/', views.FrontendMiddleWareProxy.as_view()),

]

