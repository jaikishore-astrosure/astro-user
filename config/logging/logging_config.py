from pathlib import Path
import os

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

LOGS_FILE_PATH = "logs"

LOG_FILE_DIR = os.path.join(*[BASE_DIR, LOGS_FILE_PATH])

if not os.path.exists(LOG_FILE_DIR):
    os.mkdir(path=os.path.join(*[BASE_DIR, LOGS_FILE_PATH]))

LOGGING_FILE_HANDLER = 'logging.FileHandler'
ROTATING_LOG_FILE_HANDLER = 'logging.handlers.RotatingFileHandler'
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    ''
    'handlers': {
        'file_debug': {
            'level': 'DEBUG',
            'class': LOGGING_FILE_HANDLER,
            'filename': os.path.join(*[BASE_DIR, LOGS_FILE_PATH, 'debug.log']),  # Debug log file
            'formatter': 'verbose',
        },
        'file_info': {
            'level': 'INFO',
            'class': LOGGING_FILE_HANDLER,
            'filename': os.path.join(*[BASE_DIR, LOGS_FILE_PATH, 'info.log']),   # Info log file
            'formatter': 'verbose',
        },
        'file_warning': {
            'level': 'WARNING',
            'class': LOGGING_FILE_HANDLER,
            'filename': os.path.join(*[BASE_DIR, LOGS_FILE_PATH, 'warning.log']),  # Warning log file
            'formatter': 'verbose',
        },
        'file_error': {
            'level': 'ERROR',
            'class': LOGGING_FILE_HANDLER,
            'filename': os.path.join(*[BASE_DIR, LOGS_FILE_PATH, 'error.log']),  # Error log file
            'formatter': 'verbose',
        },
        'file_logs': {
            'level': 'DEBUG',
            'class': ROTATING_LOG_FILE_HANDLER,
            'filename': os.path.join(*[BASE_DIR, LOGS_FILE_PATH, 'stream-logging.log']),  # Error log file
            'formatter': 'verbose',
            'maxBytes': 1024 * 1024 * 5,  # 5 MB
            'backupCount': 25,  # Number of backup log files to keep
        },
        'console': {
            'level': 'DEBUG',  # Log all levels (DEBUG, INFO, WARNING, ERROR, CRITICAL) to the console
            'class': 'logging.StreamHandler',
            'formatter': 'simple',  # Use the 'simple' formatter for this handler
        },
    },
    'loggers': {
        # 'django': {
        #     'handlers': ['file_debug', 'file_info', 'file_warning', 'file_error', 'console'],  # Log to both the file and console
        #     'level': 'DEBUG',
        #     'propagate': True,
        # },
        'apps.legal_pages_app': {
            'handlers': ['file_debug', 'file_info', 'file_warning', 'file_error', 'console'],  # Log to both the file and console
            'level': 'DEBUG',
            'propagate': True,
        },
        'apps.user_app': {
            'handlers': ['file_debug', 'file_info', 'file_warning', 'file_error', 'console'],  # Log to both the file and console
            'level': 'DEBUG',
            'propagate': True,
        },
        'apps.version': {
            'handlers': ['file_debug', 'file_info', 'file_warning', 'file_error', 'console'],  # Log to both the file and console
            'level': 'DEBUG',
            'propagate': True,
        },
        'api.legal_pages_app': {
            'handlers': ['file_debug', 'file_info', 'file_warning', 'file_error', 'console'],  # Log to both the file and console
            'level': 'DEBUG',
            'propagate': True,
        },
        'api.v1.user_app': {
            'handlers': ['file_debug', 'file_info', 'file_warning', 'file_error', 'console'],  # Log to both the file and console
            'level': 'DEBUG',
            'propagate': True,
        },
        'api.version': {
            'handlers': ['file_debug', 'file_info', 'file_warning', 'file_error', 'console'],  # Log to both the file and console
            'level': 'DEBUG',
            'propagate': True,
        },
        'common.middleware.custom_middlewares': {
            'handlers': ['file_logs'],  # Log to both the file and console
            'level': 'DEBUG',
            'propagate': True,
        },
        'common.authentication': {
            'handlers': ['file_logs'],  # Log to both the file and console
            'level': 'DEBUG',
            'propagate': True,
        },
        'common.decorators': {
            'handlers': ['file_logs'],  # Log to both the file and console
            'level': 'DEBUG',
            'propagate': True,
        },
        'apps.core.management.commands.call_api_on_restart': {
            'handlers': ['file_logs'],  # Log to both the file and console
            'level': 'DEBUG',
            'propagate': True,
        },
    },
}