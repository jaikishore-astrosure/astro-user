#!/bin/bash

# Command to migrate Django database
# python manage.py migrate

# Command to start Gunicorn server
gunicorn --workers=5 --threads=15 --bind 0.0.0.0:8000 --max-requests 350 --max-requests-jitter 70 astro_user_service.wsgi:application
