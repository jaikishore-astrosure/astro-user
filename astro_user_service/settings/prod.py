# PRODUCTION (PRD) SETTINGS FILE
from .base import *

# Take environment variables from .env file
environ.Env.read_env(BASE_DIR / '.env/.env.prod')

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = env('SECRET_KEY')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env('DEBUG')

ALLOWED_HOSTS = env.list('ALLOWED_HOSTS')

# # Production database settings
# DATABASES = {
#     'default': {
#         'ENGINE': 'django.db.backends.mysql',
#         'NAME': env.get_value('DB_NAME'),
#         'USER': env.get_value('DB_USER'),
#         'PASSWORD': env.get_value('DB_PASSWORD'),
#         'HOST': env.get_value('DB_HOST'),
#         'PORT': env.get_value('DB_PORT'),
#         'ATOMIC_REQUESTS': True
#     }
# }

# ================================#
# Additional development settings #
# ================================#

