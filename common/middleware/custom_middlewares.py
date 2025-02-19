from datetime import datetime
import uuid
import time
from django.conf import settings
# from datetime import datetime
# from icecream import ic as pretty_print

import traceback
from django.http import JsonResponse
from rest_framework import status
import uuid
import time
import json

from common.services import EmailServiceManager

import logging
logger = logging.getLogger(__name__)
logger = logging.getLogger('custom_middleware')


class LoggingMiddleware:
    """
    Middleware for logging request and response data along with processing time.

    Methods:
        __init__(self, get_response): Initializes the middleware.
        _get_client_ip(self, request): Retrieves the client IP address from the request.
        _get_request_id(self, request): Retrieves or generates a unique request ID.
        _decode_request_body(self, body_bytes, json_format=False, omit_request=False): Decodes the request body.
        _decode_response_body(self, response, json_format=False, omit_base64=False): Decodes the response body.
        _qparams_to_str(self, qparams, json_format=False): Converts query parameters to string.
        _filter_headers(self, headers): Filters and logs specific request headers.
        _ignore_conditions(self, request): Checks conditions to ignore certain requests.
        __call__(self, request): Main entry point for the middleware.
        primary_response(self, request, omit_base64=False, omit_request=False): Processes the request and logs data.
        process_exception(self, request, exception): Handles exceptions and logs error details.
    """

    def __init__(self, get_response):
        """Initializes the middleware with the provided get_response callable."""
        self.get_response = get_response

    def _get_client_ip(self, request):
        """
        Retrieves the client IP address from the request.

        Args:
            request (HttpRequest): The incoming HTTP request.

        Returns:
            str: The client's IP address.
        """
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip_address = x_forwarded_for.split(',')[0]
        else:
            ip_address = request.META.get('REMOTE_ADDR')
        return ip_address

    def _get_request_id(self, request):
        """
        Retrieves or generates a unique request ID.

        Args:
            request (HttpRequest): The incoming HTTP request.

        Returns:
            str: The request ID.
        """
        if 'HTTP_X_REQUEST_ID' not in request.META:
            request.META['HTTP_X_REQUEST_ID'] = str(uuid.uuid4())
        return request.META['HTTP_X_REQUEST_ID']

    def _decode_request_body(self, body_bytes, json_format=False, omit_request=False):
        """
        Decodes the request body.

        Args:
            body_bytes (bytes): The raw request body.
            json_format (bool, optional): Whether to decode as JSON. Defaults to False.
            omit_request (bool, optional): Whether to omit the request body. Defaults to False.

        Returns:
            dict or str: The decoded request body.
        """
        try:
            payload = body_bytes.decode('utf-8', errors='replace')
            if payload and json_format:
                if omit_request:
                    return {}
                return json.loads(payload)
            return {"request": payload}
        except UnicodeDecodeError as e:
            return f"Error decoding body: {e}. Request: {body_bytes}"

    def _decode_response_body(self, response, json_format=False, omit_base64=False):
        """
        Decodes the response body.

        Args:
            response (HttpResponse): The HTTP response.
            json_format (bool, optional): Whether to decode as JSON. Defaults to False.
            omit_base64 (bool, optional): Whether to omit base64 content. Defaults to False.

        Returns:
            dict or str: The decoded response body.
        """
        try:
            payload_resp = response.content.decode('utf-8', errors='replace')
            if payload_resp and json_format:
                if omit_base64:
                    return {}
                return json.loads(payload_resp)
            return {"response": payload_resp if payload_resp else ""}
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            return f"Error decoding response body: {e}. Response: {response}"

    def _qparams_to_str(self, qparams, json_format=False):
        """
        Converts query parameters to string.

        Args:
            qparams (QueryDict): The query parameters.
            json_format (bool, optional): Whether to return as JSON. Defaults to False.

        Returns:
            str or dict: The query parameters as a string or dictionary.
        """
        if qparams:
            if json_format:
                return qparams
            else:
                return str(qparams)
        else:
            return {} if json_format else ""

    def _filter_headers(self, headers):
        """
        Filters and logs specific request headers.

        Args:
            headers (dict): The request headers.

        Returns:
            dict: The filtered headers.
        """
        final_headers = {}
        allowed_headers_for_logging = (
            'X-Forwarded-For', 'Host', 'User-Agent', 'Origin', 'Referer'
        )
        for k in allowed_headers_for_logging:
            final_headers[k] = headers.get(k)
        return final_headers

    def _ignore_conditions(self, request):
        """
        Checks conditions to ignore certain requests from logging.

        Args:
            request (HttpRequest): The incoming HTTP request.

        Returns:
            bool: Whether to ignore the request.
        """
        print('request.path: ', request.path)
            # or request.path == "/api/v1/user/" \
        if request.path == "/" \
                or request.path.startswith("/admin") \
                or "/swagger" in request.path \
                or request.path == "/api/v1/system/tools/frontend/logging/middleware/" in request.path:
            return True
        return False

    def __call__(self, request):
        """
        Main entry point for the middleware.

        Args:
            request (HttpRequest): The incoming HTTP request.

        Returns:
            HttpResponse: The HTTP response.
        """
        # Avoid HealthChecker Logging
        ignore = self._ignore_conditions(request)
        print('ignore :', ignore)
        if ignore:
            return self.get_response(request)

        omit_base64 = False
        omit_request = False

        # Specific path checks for logging conditions
        if "profile/image/upload/" in request.path:
            omit_base64 = True
            omit_request = "profile/image/upload/" in request.path

        response = self.primary_response(request, omit_base64, omit_request)
        return response

    def primary_response(self, request, omit_base64=False, omit_request=False):
        """
        Processes the request and logs data.

        Args:
            request (HttpRequest): The incoming HTTP request.
            omit_base64 (bool, optional): Whether to omit base64 content. Defaults to False.
            omit_request (bool, optional): Whether to omit the request body. Defaults to False.

        Returns:
            HttpResponse: The processed HTTP response.
        """
        try:
            ip_address = self._get_client_ip(request)  # Get client IP address.
            request_id = self._get_request_id(request)  # Get or generate request ID.
            request_body = self._decode_request_body(request.body, json_format=True, omit_request=omit_request)  # Decode request body.

            # Log incoming request data
            incoming_request_log_data = f" ---> Incoming request : Date & Time {str(datetime.now())} | " \
                                        f"IP={ip_address} | " \
                                        f"ID={request_id} | " \
                                        f"Method={request.method} | " \
                                        f"PATH={request.path} | " \
                                        f"QPARAMS={request.GET.dict()} | " \
                                        f"HEADERS={request.headers} | " \
                                        f"BODY={request_body}"
            # pretty_print(incoming_request_log_data)
            print('incoming_request_log_data: ', incoming_request_log_data)
            # logger.debug(incoming_request_log_data)
            
            start_time = time.time()  # Record start time.
            response = self.get_response(request)  # Process the request.
            end_time = time.time()  # Record end time.

            duration = end_time - start_time  # Calculate duration.
            milliseconds = int(duration * 1000)  # Convert duration to milliseconds.

            response_body = self._decode_response_body(response, json_format=True, omit_base64=omit_base64)  # Decode response body.
            qparams = self._qparams_to_str(request.GET.dict(), json_format=True)  # Convert query parameters to string.
            filtered_headers_dict = self._filter_headers(request.headers)  # Filter request headers.

            try:
                user_data = json.dumps(request.user)  # Serialize user data to JSON.
            except Exception:
                user_data = str(request.user) if request.user else ""  # Fallback to string representation.

            microseconds = int(duration * 1000000)
            
            total_execution_time = f" ===> TOTAL EXECUTION TIME :: API: {request.path} | " \
                        f"Method: {request.method} | " \
                        f"Start Time: {start_time} | " \
                        f"End Time: {end_time} | " \
                        f"Duration: {duration:4f} seconds, {milliseconds} milliseconds, {microseconds} microseconds"
            
            # pretty_print(total_execution_time)
            # logger.debug(total_execution_time)
            print('total_execution_time: ', total_execution_time)
            
            log_data = {
                'timestamp': int(time.time()),  # Current timestamp.
                'request_id': request_id,  # Request ID.
                'ip_address': ip_address,  # Client IP address.
                'user_data': user_data,  # User data.
                'method': request.method,  # HTTP method.
                'path': request.path,  # Request path.
                'query_params': f"---- {qparams} ----",  # Query parameters.
                'request_body': f"---- {request_body} ----",  # Request body.
                'response_body': response_body,  # Response body.
                'status_code': f"{response.status_code}",  # Response status code.
                'start_time': int(start_time),  # Start time.
                'end_time': int(end_time),  # End time.
                'duration_milliseconds': milliseconds,  # Duration in milliseconds.
                **filtered_headers_dict,  # Filtered headers.
            }
            
            # if log_data.get('status_code') != 200:
            #     _send_failure_email_notification("API failed in User service", json.dumps(log_data))
            
            # Log data to the logger
            log_data = json.dumps(log_data)
            # logger.info(log_data)
            print('--- Success log_data: ', log_data)
            
            return response
        except Exception as e:
            return self.process_exception(request, e)

    def process_exception(self, request, exception):
        """
        Handles exceptions and logs error details.

        Args:
            request (HttpRequest): The incoming HTTP request.
            exception (Exception): The exception that occurred.

        Returns:
            JsonResponse: The error response.
        """
        ip_address = self._get_client_ip(request)  # Get client IP address.
        request_id = self._get_request_id(request)  # Get or generate request ID.

        # Get the full error string, including the traceback
        traceback_info = traceback.format_exc()
        exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"

        # error_data = {
        #     'request_id': request_id,  # Request ID.
        #     'ip_address': ip_address,  # Client IP address.
        #     'method': request.method,  # HTTP method.
        #     'path': request.path,  # Request path.
        #     'exception_class': exception_class,  # Exception class.
        #     'exception_info': exception_info,  # Exception info.
        #     'traceback_info': traceback_info,  # Traceback info.
        # }

        # print("19 " * 10)
        # # Log error data to the logger
        # error_log_data = json.dumps(error_data)
        # print("20 " * 10)
        # # logger.error(error_log_data)
        # print('error_log_data : ', error_log_data)

        # print("21 " * 10)
        # # Return an error response
        
        # error_data_str = f"""
        #     'request_id': {request_id}  # Request ID.
        #     'ip_address': {ip_address}  # Client IP address.
        #     'method': {request.method}  # HTTP method.
        #     'path': {request.path}  # Request path.
        #     'exception_class': {exception_class}  # Exception class.
        #     'exception_info': {exception_info}  # Exception info.
        #     'traceback_info': {traceback_info}  # Traceback info.
        # """
        # # print("22 " * 10)
        # # _send_failure_email_notification("API failed in User service", error_data_str)
        # # print("23 " * 10)
        
        # return JsonResponse({'error': 'An error occurred'}, status=500)

        request_body = self._decode_request_body(request.body, json_format=True)

        try:
            user_data = json.dumps(request.user)
        except Exception:
            user_data = str(request.user) if request.user else ""

        qparams = self._qparams_to_str(request.GET.dict(), json_format=True)
        filtered_headers_dict = self._filter_headers(request.headers)
        
        log_data = {
            'timestamp': int(time.time()),
            'request_id': request_id,
            'ip_address': ip_address,  # Client IP address.
            'user_data': user_data,
            'method': request.method,
            'path': request.path,
            'query_params': f"---- {qparams} ----",
            'request_body': f"---- {request_body} ----",
            'status_code': "500",
            **filtered_headers_dict,
            "traceback_info": traceback_info,
            "exception_class": exception_class,
            "execption_info": exception_info
        }

        print('--- Error log_data: ', log_data)
        #? we dont have to seperately trigger logging.
        #? automatically the error will be logged to the logger, based on the JSONResponse below.
        #? otherwise, duplicate logging will happen.

        return JsonResponse(data={
                "error": "Something went wrong.",
                "detail": "Something went wrong! Check the logs & Please try again in sometime.",
                **log_data
            },
            safe=False,
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

def _send_failure_email_notification(subject, message):
    """
    Logs an error message and sends an email notification.
    """
    # logger.error(message)

    # subject = f"Astrology API Failure Notification: {response.request.method} {response.url}"
    message_body = f"""
    An request has failed on `{settings.STAGE_SERVICE.upper()}` service, `{settings.STAGE_SETUP.upper()}` environment.

    Message: {message}
    """
    
    recipient_list = settings.ADMIN_EMAIL  # Add the email addresses of the recipients here
    email_service_manager_object = EmailServiceManager()
    email_service_manager_object.dispatch_email(subject, recipient_list, message=message_body)


# class LoggingMiddleware:
#     def __init__(self, get_response):
#         self.get_response = get_response

#     def _get_client_ip(self, request):
#         x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
#         if x_forwarded_for:
#             ip = x_forwarded_for.split(',')[0]
#         else:
#             ip = request.META.get('REMOTE_ADDR')
#         return ip

#     def _get_request_id(self, request):
#         if 'HTTP_X_REQUEST_ID' not in request.META:
#             request.META['HTTP_X_REQUEST_ID'] = str(uuid.uuid4())
#         return request.META['HTTP_X_REQUEST_ID']

#     def _decode_request_body(self, body_bytes):
#         try:
#             return body_bytes.decode('utf-8', errors='replace')
#         except UnicodeDecodeError as e:
#             return f"Error decoding body: {e}"

#     def __call__(self, request):
#         # Avoid HealthChecker Logging
#         if request.path == "/":
#             return self.get_response(request)

#         # Log incoming request data
#         request_id = self._get_request_id(request)
#         request_ip = self._get_client_ip(request)
#         decoded_body = self._decode_request_body(request.body)
#         incoming_request_log_data = f" ---> Incoming request : Date & Time {str(datetime.now())} | " \
#                                     f"IP={request_ip} | " \
#                                     f"ID={request_id} | " \
#                                     f"Method={request.method} | " \
#                                     f"PATH={request.path} | " \
#                                     f"QPARAMS={request.GET.dict()} | " \
#                                     f"HEADERS={request.headers} | " \
#                                     f"BODY={decoded_body}"
#         pretty_print(incoming_request_log_data)
#         logger.info(incoming_request_log_data)
        
#         # API Timing Loggers
#         start_time = time.time()
#         # Get the response
#         response = self.get_response(request)
#         end_time = time.time()
#         duration = end_time - start_time
#         milliseconds = int(duration * 1000)
#         microseconds = int(duration * 1000000)
        
#         total_execution_time = f" ===> TOTAL EXECUTION TIME :: API: {request.path} | " \
#                     f"Method: {request.method} | " \
#                     f"Start Time: {start_time} | " \
#                     f"End Time: {end_time} | " \
#                     f"Duration: {duration:4f} seconds, {milliseconds} milliseconds, {microseconds} microseconds"
        
#         pretty_print(total_execution_time)
#         logger.debug(total_execution_time)
        
#         # Log outgoing response data
#         outgoing_request_log_data = f" ---> Outgoing response: ID={request_id} | " \
#                                     f"STATUS={response.status_code}"
#         pretty_print(outgoing_request_log_data)
#         logger.info(outgoing_request_log_data)

#         return response

#     def process_exception(self, request, exception):
#         """
#         Processes exceptions during handling of a http request.
#         """
#         request_id = self._get_request_id(request)
#         # Get the full error string, including the traceback
#         error_str = f"Error Request: ID={request_id} Method={request.method} PATH={request.path} Error={exception.__class__.__name__}: {exception}, TRACEBACK={traceback.format_exc()}"
#         logger.error(error_str)

#         # print(error_str)

#         return JsonResponse(
#             data={
#                 "detail": "Something went wrong! Check the logs & Please try again in sometime.",
#                 "error_log": error_str if settings.DEBUG else "",
#             },
#             safe=False,
#             status=status.HTTP_500_INTERNAL_SERVER_ERROR)
