from django.urls import path

# CUSTOM APP LOAD
from api.version import views as version_views


urlpatterns = [
    path('system/tools/version-check/', version_views.AppAPIVersionView.as_view(), name='version_check_api'),
]

