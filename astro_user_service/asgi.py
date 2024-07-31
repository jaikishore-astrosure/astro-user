"""
ASGI config for astro_user_service project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.0/howto/deployment/asgi/
"""

import os
import subprocess
import logging

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'astro_user_service.settings.uat')

application = get_asgi_application()

# Call the custom management command
try:
    subprocess.call(['python', 'manage.py', 'call_api_on_restart'])
    logging.info("Successfully called the API on restart")
except Exception as e:
    logging.error(f"Error calling the API on restart: {e}")
    
    