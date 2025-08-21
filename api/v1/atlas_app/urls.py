from django.urls import path
from .views import AddIPToAtlasView

urlpatterns = [
    path('add-ip/', AddIPToAtlasView.as_view(), name='add-ip-to-atlas'),
]
