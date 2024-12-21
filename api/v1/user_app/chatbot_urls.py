from django.urls import path

# CUSTOM APP LOAD
from . import chatbot_views


urlpatterns = [
    
    path('chatbot/report-inappropriate-response/', chatbot_views.ChatBotResponseFlagAsInappropriateView.as_view(), name='report-inappropriate-response'),  
    
]

