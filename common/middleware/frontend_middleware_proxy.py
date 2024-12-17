import logging
import time
import json

logger = logging.getLogger('frontend_logging_middleware')

def trigger_logging(request):
    # Store request body for reuse
    body = request.body.decode('utf-8')
    body_data = json.loads(body) if body else {}

    # Extract payload and error level
    payload = body_data.get('data', {})
    error_level = request.GET.get('error_level', 'INFO').upper()

    log_data = {
        'timestamp': int(time.time()),
        'data': f'----- {payload} -----',
        'level': error_level,
        'response_body': '----- {"success": true} -----'
    }

    log_data = json.dumps(log_data)

    if error_level == 'error':
        logger.error(log_data)
    else:
        logger.info(log_data)