import logging
import traceback
from django.http import JsonResponse
from rest_framework import status
import uuid
import time
from django.conf import settings
from icecream import ic

logger = logging.getLogger(__name__)

class LoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def _get_request_id(self, request):
        if 'HTTP_X_REQUEST_ID' not in request.META:
            request.META['HTTP_X_REQUEST_ID'] = str(uuid.uuid4())
        return request.META['HTTP_X_REQUEST_ID']

    def _decode_request_body(self, body_bytes):
        try:
            return body_bytes.decode('utf-8', errors='replace')
        except UnicodeDecodeError as e:
            return f"Error decoding body: {e}"

    def _decode_request_body(self, body_bytes):
        try:
            return body_bytes.decode('utf-8', errors='replace')
        except UnicodeDecodeError as e:
            return f"Error decoding body: {e}"

    def __call__(self, request):
        # Avoid HealthChecker Logging
        if request.path == "/":
            return self.get_response(request)

        # Log incoming request data
        request_id = self._get_request_id(request)
        decoded_body = self._decode_request_body(request.body)
        incoming_request_log_data = f"Incoming request: ID={request_id} Method={request.method} PATH={request.path} QPARAMS={request.GET.dict()} HEADERS={request.headers} BODY={decoded_body}"
        logger.info(incoming_request_log_data)
        
        # API Timing Loggers
        start_time = time.time()
        # Get the response
        response = self.get_response(request)
        end_time = time.time()
        duration = end_time - start_time
        milliseconds = int(duration * 1000)
        microseconds = int(duration * 1000000)
        
        logging_str = f"===> TOTAL EXECUTION TIME :: API: {request.path} | " \
                    f"Method: {request.method} | " \
                    f"Start Time: {start_time} | " \
                    f"End Time: {end_time} | " \
                    f"Duration: {duration:4f} seconds, {milliseconds} milliseconds, {microseconds} microseconds"
        
        ic(logging_str)
        logger.info(logging_str)
        
        # Log outgoing response data
        outgoing_request_log_data = f"Outgoing response: ID={request_id} STATUS={response.status_code}"
        logger.info(outgoing_request_log_data)

        return response

    def process_exception(self, request, exception):
        """
        Processes exceptions during handling of a http request.
        """
        request_id = self._get_request_id(request)
        # Get the full error string, including the traceback
        error_str = f"Error Request: ID={request_id} Method={request.method} PATH={request.path} Error={exception.__class__.__name__}: {exception}, TRACEBACK={traceback.format_exc()}"
        logger.error(error_str)

        # print(error_str)

        return JsonResponse(
            data={
                "detail": "Something went wrong! Check the logs & Please try again in sometime.",
                "error_log": error_str if settings.DEBUG else "",
            },
            safe=False,
            status=status.HTTP_500_INTERNAL_SERVER_ERROR)
