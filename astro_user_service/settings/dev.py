# DEVELOPMENT (DEV) SETTINGS FILE
from .base import *

# Take environment variables from .env file
environ.Env.read_env(BASE_DIR / '.env/.env.dev')

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = env.get_value('SECRET_KEY')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env.get_value('DEBUG')

ALLOWED_HOSTS = env.list('ALLOWED_HOSTS')

ALLOWED_CIDR_NETS = ['172.28.0.0/16']

if DEBUG:
    ALLOWED_HOSTS += ['127.0.0.1']

BACKEND_DOMAIN_URL = env.get_value('BACKEND_DOMAIN_URL')
LANGUAGE_DOMAIN_URL = env.get_value('LANGUAGE_DOMAIN_URL')
LANGUAGE_TRANSLATION_ENDPOINT_URL = env.get_value('LANGUAGE_TRANSLATION_ENDPOINT_URL')
LANGUAGE_LIST_ENDPOINT_URL = env.get_value('LANGUAGE_LIST_ENDPOINT_URL')

LANGUAGE_TRANSLATION_CACHE_KEY=env.get_value('LANGUAGE_TRANSLATION_CACHE_KEY', default='language_config')
LANGUAGE_LIST_CACHE_KEY=env.get_value('LANGUAGE_LIST_CACHE_KEY', default='language_list')

# # Development database settings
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

# Use the private key from the .env file
RSA_PRIVATE_KEY = env.get_value('RSA_PRIVATE_KEY').replace('\\n', '\n')

# Use the public key from the .env file
RSA_PUBLIC_KEY = env.get_value('RSA_PUBLIC_KEY').replace('\\n', '\n')

# Vault Setup
VAULT_ADDRESS = env.get_value("VAULT_ADDRESS")
VAULT_APP_ROLE_ID = env.get_value("ROLE_ID")
VAULT_APP_SECRET_ID = env.get_value("SECRET_ID")
VAULT_APP_CLIENT = hvac.Client(url=VAULT_ADDRESS)
VAULT_APP_CLIENT.token = None

VAULT_ANON_USER_TOKEN_BUCKET_PATH = env.get_value("VAULT_ANON_USER_TOKEN_BUCKET_PATH")
VAULT_GUEST_USER_CRED_BUCKET = env.get_value("VAULT_GUEST_USER_CRED_BUCKET")

VAULT_LOGIN_USER_TOKEN_BUCKET_PATH = env.get_value("VAULT_LOGIN_USER_TOKEN_BUCKET_PATH")
VAULT_USER_CRED_BUCKET = env.get_value("VAULT_USER_CRED_BUCKET")

VAULT_ADMIN_USER_TOKEN_BUCKET_PATH = env.get_value("VAULT_ADMIN_USER_TOKEN_BUCKET_PATH")
VAULT_ADMIN_USER_CRED_BUCKET = env.get_value("VAULT_ADMIN_USER_CRED_BUCKET")

MONGODB = env.get_value("MONGODB")
MONGODB_PRIMARY_DB_NAME = env.get_value("MONGODB_PRIMARY_DB_NAME")

BY_PASS_OTP = env.get_value('BY_PASS_OTP', default=False)
BY_PASS_OTP_FOR_USER = env.get_value('BY_PASS_OTP_FOR_USER', None)
BY_PASS_OTP_VALUE = env.int('BY_PASS_OTP_VALUE', default=None)

# AWS SES Email Service settings
AWS_ACCESS_KEY_ID=env.get_value('AWS_SES_ACCESS_KEY_ID')
AWS_SECRET_ACCESS_KEY=env.get_value('AWS_SES_SECRET_ACCESS_KEY')
AWS_SES_REGION_NAME=env.get_value('AWS_SES_REGION_NAME')
AWS_SES_REGION_ENDPOINT=env.get_value('AWS_SES_REGION_ENDPOINT')

AWS_S3_CUSTOM_DOMAIN=env.get_value('AWS_S3_CUSTOM_DOMAIN')
AWS_S3_BUCKET_NAME=env.get_value('AWS_S3_BUCKET_NAME')
AWS_S3_PROFILE_IMAGE_UPLOAD_PATH=env.get_value('AWS_S3_PROFILE_IMAGE_UPLOAD_PATH')

AWS_SES_AUTO_THROTTLE = 0.5  # (default; safety factor applied to rate limit)

# setting default email backend service
EMAIL_BACKEND=env.get_value('EMAIL_BACKEND')

# setting default email for sending email through SES
DEFAULT_FROM_EMAIL=env.get_value('DEFAULT_FROM_EMAIL')

ADMIN_EMAIL=env.get_value('ADMIN_EMAIL')

KARIX_ACCOUNT_SID=env.get_value('KARIX_ACCOUNT_SID')
KARIX_AUTH_TOKEN=env.get_value('KARIX_AUTH_TOKEN')
KARIX_SMS_SENDER_ID=env.get_value('KARIX_SMS_SENDER_ID')

FACEBOOK_APP_SECRET_KEY=env.get_value('FACEBOOK_APP_SECRET_KEY')

MAXMIND_ACCOUNT_ID=env.get_value('GEOIP2_MAXMIND_ACCOUNT_ID')
MAXMIND_LICENSE_KEY=env.get_value('GEOIP2_MAXMIND_LICENSE_KEY')
MAXMIND_HOST=env.get_value('GEOIP2_MAXMIND_HOST')

ASTRO_BASE_URL = env.get_value('ASTRO_BASE_URL')
ASTRO_API_KEY = env.get_value('ASTRO_API_KEY')
ASTRO_USER_ID = env.get_value('ASTRO_USER_ID')

GEOLOCATION_MAP_API_KEY = env.get_value('GEOLOCATION_MAP_API_KEY')
                                    