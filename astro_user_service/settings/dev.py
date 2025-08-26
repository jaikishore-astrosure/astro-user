# DEVELOPMENT (DEV) SETTINGS FILE
from .base import *
import environ
import hvac

# from cryptography.hazmat.backends import default_backend
# from cryptography.hazmat.primitives import serialization

# Initialize environment variables
env = environ.Env(
    # set casting, default value
    DEBUG=(bool, False),
    BY_PASS_EMAIL_OTP=(bool, False),
    BY_PASS_MOBILE_OTP=(bool, False),
    DISABLE_ALL_CUSTOM_LOGGING=(bool, False),
)

# Take environment variables from .env file
environ.Env.read_env(BASE_DIR / '.env/.env.dev')

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = env.get_value('SECRET_KEY')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env.get_value('DEBUG')

ALLOWED_HOSTS = env.list('ALLOWED_HOSTS')

ALLOWED_CIDR_NETS = ['192.168.0.0/16']

if DEBUG:
    ALLOWED_HOSTS += ['127.0.0.1']

STAGE_SETUP = env.get_value("STAGE_SETUP")
STAGE_SERVICE = env.get_value("STAGE_SERVICE")
DISABLE_ALL_CUSTOM_LOGGING = env.get_value('DISABLE_ALL_CUSTOM_LOGGING')

if not DISABLE_ALL_CUSTOM_LOGGING:
    MIDDLEWARE += [
        # CUSTOM MIDDLEWARES:
        'common.middleware.LoggingMiddleware',
    ]

BACKEND_DOMAIN_URL = env.get_value('BACKEND_DOMAIN_URL')
LANGUAGE_DOMAIN_URL = env.get_value('LANGUAGE_DOMAIN_URL')
LANGUAGE_TRANSLATION_ENDPOINT_URL = env.get_value('LANGUAGE_TRANSLATION_ENDPOINT_URL')
LANGUAGE_LIST_ENDPOINT_URL = env.get_value('LANGUAGE_LIST_ENDPOINT_URL')

LANGUAGE_TRANSLATION_CACHE_KEY=env.get_value('LANGUAGE_TRANSLATION_CACHE_KEY', default='language_config')
LANGUAGE_LIST_CACHE_KEY=env.get_value('LANGUAGE_LIST_CACHE_KEY', default='language_list')
CONFIGURATIONS_LIST_CACHE_KEY=env.get_value('CONFIGURATIONS_LIST_CACHE_KEY', default='configurations_list')


# ================================#
# Additional development settings #
# ================================#

# Use the private key from the .env file
RSA_PRIVATE_KEY = env.get_value('RSA_PRIVATE_KEY').replace('\\n', '\n')

# Use the public key from the .env file
RSA_PUBLIC_KEY = env.get_value('RSA_PUBLIC_KEY').replace('\\n', '\n')

# # Generate public key from private key
# RSA_PUBLIC_KEY = serialization.load_pem_private_key(RSA_PRIVATE_KEY.encode(), password=None, backend=default_backend()).public_key()
# RSA_PUBLIC_KEY = RSA_PUBLIC_KEY.public_bytes(encoding=serialization.Encoding.PEM, format=serialization.PublicFormat.SubjectPublicKeyInfo).decode().replace('\\n', '\n')

# # Fernet Key for Cryptographic Encryption & Decryption
# FERNET_KEY = env.get_value("FERNET_KEY")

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

# MongoDB Connection Settings
MONGODB = env.get_value("MONGODB")
MONGODB_PRIMARY_DB_NAME = env.get_value("MONGODB_PRIMARY_DB_NAME")

# MongoDB Connection Pool Settings, OPTIONS
MONGODB_OPTIONS = {
    "minPoolSize": env.int("MONGO_MIN_POOL_SIZE", default=10),  # Minimum number of connections in the pool (default: 10)
    "maxPoolSize": env.int("MONGO_MAX_POOL_SIZE", default=100),  # Maximum number of connections in the pool (default: 100)
    "retryWrites": env.bool("MONGO_RETRY_WRITES", default=True),  # Enables automatic retry on write conflicts (default: True)
    "retryReads": env.bool("MONGO_RETRY_READS", default=True),  # Enables automatic retry on read failures (default: True)
    "w": env.str("MONGO_WRITE_CONCERN", default="majority"),  # Write concern level (default: "majority" ensures replication across nodes)
    "journal": env.bool("MONGO_JOURNAL", default=True),  # Ensures write operations are durable using MongoDB journaling (default: True)
    "connectTimeoutMS": env.int("MONGO_CONNECT_TIMEOUT_MS", default=10000),  # Connection timeout in milliseconds (default: 10000ms)
    "serverSelectionTimeoutMS": env.int("MONGO_SERVER_SELECTION_TIMEOUT_MS", default=30000),  # Time to wait for a server selection (default: 30000ms)
    "socketTimeoutMS": env.int("MONGO_SOCKET_TIMEOUT_MS", default=60000),  # Maximum time MongoDB waits for a server response (default: 60000ms)
    "wtimeoutMS": env.int("MONGO_WRITE_TIMEOUT_MS", default=2500),  # Maximum time a write operation will wait before timing out (default: 2500ms)
    "maxIdleTimeMS": env.int("MONGO_MAX_IDLE_TIME_MS", default=60000),  # Maximum idle time before a connection is closed (default: 60000ms)
    "waitQueueTimeoutMS": env.int("MONGO_WAIT_QUEUE_TIMEOUT_MS", default=5000)  # Maximum wait time in queue if connections are full (default: 5000ms)
}

BY_PASS_EMAIL_OTP = env.get_value('BY_PASS_EMAIL_OTP', default=False)
BY_PASS_MOBILE_OTP = env.get_value('BY_PASS_MOBILE_OTP', default=False)
BY_PASS_OTP_VALUE = env.int('BY_PASS_OTP_VALUE', default=None)
BY_PASS_OTP_FOR_USER_MOBILE_NUMBER = env.get_value('BY_PASS_OTP_FOR_USER_MOBILE_NUMBER', default=None)

# AWS SES Email Service settings
AWS_ACCESS_KEY_ID=env.get_value('AWS_SES_ACCESS_KEY_ID')
AWS_SECRET_ACCESS_KEY=env.get_value('AWS_SES_SECRET_ACCESS_KEY')
AWS_SES_REGION_NAME=env.get_value('AWS_SES_REGION_NAME')
AWS_SES_REGION_ENDPOINT=env.get_value('AWS_SES_REGION_ENDPOINT')

AWS_S3_CUSTOM_DOMAIN=env.get_value('AWS_S3_CUSTOM_DOMAIN')
AWS_S3_BUCKET_NAME=env.get_value('AWS_S3_BUCKET_NAME')
AWS_S3_PROFILE_IMAGE_UPLOAD_PATH=env.get_value('AWS_S3_PROFILE_IMAGE_UPLOAD_PATH')
AWS_S3_FEEDBACK_ATTACHMENTS_UPLOAD_PATH=env.get_value('AWS_S3_FEEDBACK_ATTACHMENTS_UPLOAD_PATH')
SLACK_FEEDBACK_WEBHOOK_URL = env.get_value('SLACK_FEEDBACK_WEBHOOK_URL')

AWS_SES_AUTO_THROTTLE = 0.5  # (default; safety factor applied to rate limit)

# setting default email backend service
EMAIL_BACKEND=env.get_value('EMAIL_BACKEND')

# setting default email for sending email through SES
DEFAULT_FROM_EMAIL=env.get_value('DEFAULT_FROM_EMAIL')

ADMIN_EMAIL=env.list('ADMIN_EMAIL')

FACEBOOK_APP_SECRET_KEY=env.get_value('FACEBOOK_APP_SECRET_KEY')

MAXMIND_ACCOUNT_ID=env.get_value('GEOIP2_MAXMIND_ACCOUNT_ID')
MAXMIND_LICENSE_KEY=env.get_value('GEOIP2_MAXMIND_LICENSE_KEY')
MAXMIND_HOST=env.get_value('GEOIP2_MAXMIND_HOST')

ASTRO_BASE_URL = env.get_value('ASTRO_BASE_URL')
ASTRO_API_KEY = env.get_value('ASTRO_API_KEY')
ASTRO_USER_ID = env.get_value('ASTRO_USER_ID')
ASTRO_PROVIDER = env.get_value('ASTRO_PROVIDER')

ASTROSURE_API_BASE_URL = env.get_value('ASTROSURE_API_BASE_URL')
ASTROSURE_API_INDIAN_ASTROLOGY_TYPE = env.get_value('ASTROSURE_API_INDIAN_ASTROLOGY_TYPE')
ASTROSURE_API_KEY = env.get_value('ASTROSURE_API_KEY')
ASTROSURE_PROVIDER = env.get_value('ASTROSURE_PROVIDER')

GEOLOCATION_MAP_API_KEY = env.get_value('GEOLOCATION_MAP_API_KEY')

SMS_OTP_API_URL = env.get_value('SMS_OTP_API_URL')
IND_SMS_OTP_API_AUTH_TOKEN_KEY = env.get_value('IND_SMS_OTP_API_AUTH_TOKEN_KEY')
IND_SMS_OTP_DLT_ENTITY_ID = env.get_value('IND_SMS_OTP_DLT_ENTITY_ID')
IND_SMS_OTP_DLT_TEMPLATE_ID = env.get_value('IND_SMS_OTP_DLT_TEMPLATE_ID')
IND_SMS_SENDER_ID=env.get_value('IND_SMS_SENDER_ID')

INT_SMS_OTP_API_AUTH_TOKEN_KEY=env.get_value('INT_SMS_OTP_API_AUTH_TOKEN_KEY')
INT_SMS_SENDER_ID=env.get_value('INT_SMS_SENDER_ID')

WHATSAPP_BUSINESS_ACCESS_TOKEN=env.get_value('WHATSAPP_BUSINESS_ACCESS_TOKEN')
WHATSAPP_BUSINESS_PHONE_NUMBER_ID=env.get_value('WHATSAPP_BUSINESS_PHONE_NUMBER_ID')
WHATSAPP_BUSINESS_OTP_TEMPLATE_NAME=env.get_value('WHATSAPP_BUSINESS_OTP_TEMPLATE_NAME')

# Apple Social Login
APPLE_PRIVATE_KEY=env.get_value('APPLE_PRIVATE_KEY').replace('\\n', '\n')
APPLE_KEY_ID=env.get_value('APPLE_KEY_ID')
APPLE_TEAM_ID=env.get_value('APPLE_TEAM_ID')
APPLE_CLIENT_ID=env.get_value('APPLE_CLIENT_ID')
WEB_APPLE_CLIENT_ID=env.get_value('WEB_APPLE_CLIENT_ID')
FEEDBACK_EMAILS=env.get_value('FEEDBACK_EMAILS')

if not DEBUG:
    # Security settings
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_SSL_REDIRECT = False
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'

# trust only hosted backend server.
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS')

if DEBUG:
    CSRF_TRUSTED_ORIGINS += ['http://127.0.0.1', 'http://localhost']


KEYDB_HOST = env.get_value('KEYDB_HOST')
KEYDB_PORT = env.int('KEYDB_PORT')
KEYDB_USERNAME = env.get_value('KEYDB_USERNAME')
KEYDB_PASSWORD = env.get_value('KEYDB_PASSWORD')
SOCKET_TIMEOUT = env.int('SOCKET_TIMEOUT', default=30)    
AUTH_DB_INDEX = env.int('AUTH_DB_INDEX', default=1)    
RATE_LIMIT_DB_INDEX = env.int('RATE_LIMIT_DB_INDEX', default=2)    

# MASTER API
MASTER_API_KEY = env.get_value('MASTER_API_KEY')

DATA_UPLOAD_MAX_MEMORY_SIZE = env.int("DATA_UPLOAD_MAX_MEMORY_SIZE", default=104857600)
FILE_UPLOAD_MAX_MEMORY_SIZE = env.int("FILE_UPLOAD_MAX_MEMORY_SIZE", default=0)
DATA_UPLOAD_MAX_NUMBER_FIELDS = env.int("DATA_UPLOAD_MAX_NUMBER_FIELDS", default=20000)

    
# ======================
# LOGGING CONFIGURATION
# ======================
from common.middleware import (CustomJsonFormatterFluentdLogging, CustomJsonFormatterFileLogging)


LOGS_FILE_PATH = "logs"

LOG_FILE_DIR = os.path.join(*[BASE_DIR, LOGS_FILE_PATH])

if not os.path.exists(LOG_FILE_DIR):
    os.mkdir(path=os.path.join(*[BASE_DIR, LOGS_FILE_PATH]))

LOGGING_FILE_HANDLER = 'logging.FileHandler'
ROTATING_LOG_FILE_HANDLER = 'logging.handlers.RotatingFileHandler'

if not DISABLE_ALL_CUSTOM_LOGGING:
    LOGGING = {
        'version': 1,
        'disable_existing_loggers': True,
        'formatters': {
            'verbose': {
                'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
                'style': '{',
            },
            'simple': {
                'format': '{levelname} {message}',
                'style': '{',
            },
            'json_fluent_compatible': {
                '()': CustomJsonFormatterFluentdLogging,
            },
            'json_file_compatible': {
                '()': CustomJsonFormatterFileLogging,
            },
        },
        ''
        'handlers': {
            'file_debug': {
                'level': 'DEBUG',
                'class': ROTATING_LOG_FILE_HANDLER,
                'maxBytes': 1024 * 1024 * 5,  # 5 MB
                'backupCount': 10,  # Number of backup log files to keep
                'filename': os.path.join(*[BASE_DIR, "logs", 'debug.log']),  # Debug log file
                'formatter': 'verbose',
            },
            'file_info': {
                'level': 'INFO',
                'class': ROTATING_LOG_FILE_HANDLER,
                'maxBytes': 1024 * 1024 * 5,  # 5 MB
                'backupCount': 10,  # Number of backup log files to keep
                'filename': os.path.join(*[BASE_DIR, "logs", 'info.log']),   # Info log file
                'formatter': 'verbose',
            },
            'file_warning': {
                'level': 'WARNING',
                'class': ROTATING_LOG_FILE_HANDLER,
                'maxBytes': 1024 * 1024 * 5,  # 5 MB
                'backupCount': 10,  # Number of backup log files to keep
                'filename': os.path.join(*[BASE_DIR, "logs", 'warning.log']),  # Warning log file
                'formatter': 'verbose',
            },
            'file_error': {
                'level': 'ERROR',
                'class': ROTATING_LOG_FILE_HANDLER,
                'maxBytes': 1024 * 1024 * 5,  # 5 MB
                'backupCount': 10,  # Number of backup log files to keep
                'filename': os.path.join(*[BASE_DIR, "logs", 'error.log']),  # Error log file
                'formatter': 'verbose',
            },
            'file_plain_logs': {
                'level': 'DEBUG',
                'class': ROTATING_LOG_FILE_HANDLER,
                'filename': os.path.join(*[BASE_DIR, "logs", 'stream-logging.log']),  # Error log file
                'formatter': 'verbose',
                'maxBytes': 1024 * 1024 * 5,  # 5 MB
                'backupCount': 10,  # Number of backup log files to keep
            },
            'file_json_logs': {
                'level': 'DEBUG',
                'class': ROTATING_LOG_FILE_HANDLER,
                'filename': os.path.join(*[BASE_DIR, "logs", 'json-logging.log']),  # Error log file
                'formatter': 'json_file_compatible',
                'maxBytes': 1024 * 1024 * 5,  # 5 MB
                'backupCount': 10,  # Number of backup log files to keep
            },
            'console': {
                'level': 'DEBUG',  # Log all levels (DEBUG, INFO, WARNING, ERROR, CRITICAL) to the console
                'class': 'logging.StreamHandler',
                'formatter': 'simple',  # Use the 'simple' formatter for this handler
            },
            'fluentd': {
                'level': 'DEBUG',
                'class': 'fluent.handler.FluentHandler',
                'tag': f'django.astrokure.{STAGE_SETUP}.{STAGE_SERVICE}.server',
                
                # 'host': 'localhost',
                # 'host': 'fluentd.efk-stack.svc.cluster.local',
                # 'host': 'fluentd.logging.svc.cluster.local',
                'host': 'fluentd.logging.svc.cluster.local',

                'port': 24224,  # Match the port used in Fluentd configuration
                'formatter': 'json_fluent_compatible',
            },
        },
        'loggers': {
            # 'user': {
            #     'handlers': ['file_debug', 'file_info', 'file_warning', 'file_error', 'console'],  # Log to both the file and console
            #     'level': 'DEBUG',
            #     'propagate': True,
            # },
            # 'product': {
            #     'handlers': ['file_debug', 'file_info', 'file_warning', 'file_error', 'console'],  # Log to both the file and console
            #     'level': 'DEBUG',
            #     'propagate': True,
            # },
            # 'api': {
            #     'handlers': ['file_debug', 'file_info', 'file_warning', 'file_error', 'console'],  # Log to both the file and console
            #     'level': 'DEBUG',
            #     'propagate': True,
            # },
            # 'audit': {
            #     'handlers': ['file_debug', 'file_info', 'file_warning', 'file_error', 'console'],  # Log to both the file and console
            #     'level': 'DEBUG',
            #     'propagate': True,
            # },
            # 'location': {
            #     'handlers': ['file_debug', 'file_info', 'file_warning', 'file_error', 'console'],  # Log to both the file and console
            #     'level': 'DEBUG',
            #     'propagate': True,
            # },
            # 'kuremeds.custom_middlewares': {
            #     'handlers': ['file_logs'],  # Log to both the file and console
            #     'level': 'DEBUG',
            #     'propagate': True,
            # },
            # 'kuremeds.authentication': {
            #     'handlers': ['file_logs'],  # Log to both the file and console
            #     'level': 'DEBUG',
            #     'propagate': True,
            # },

            #? All files logging enabled both at console and files.

            '': {
                'handlers': ['file_debug', 'file_info', 'file_warning', 'file_error', 'file_plain_logs', 'console'],
                'level': 'DEBUG',
                'propagate': True,
            },
            'custom_middleware': {
                'handlers': ['file_json_logs', 'fluentd'], # 'fluentd', 'console'],
                'level': 'DEBUG',
                'propagate': True,
            },
            'frontend_logging_middleware': {
                'handlers': ['file_json_logs', 'fluentd'], # 'fluentd', 'console'],
                'level': 'DEBUG',
                'propagate': True,
            },
        },
    }
    
# Don't add new variables after this line
