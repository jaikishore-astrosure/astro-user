"""
ASGI config for astro_user_service project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.0/howto/deployment/asgi/
"""

import os
import subprocess

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE',
                      'astro_user_service.settings.dev')

application = get_asgi_application()

# Call the custom management command
try:
    subprocess.call(['python', 'manage.py', 'call_api_on_restart'])
    print("INFO : Successfully called services on restart")
except Exception as e:
    print(f"ERROR : Failed to call services on restart: {e}")
