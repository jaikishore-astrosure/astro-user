import base64
import logging
import requests
from django.conf import settings
from requests.exceptions import HTTPError, RequestException

from icecream import ic as pretty_print
import time
import json
from common.services import EmailServiceManager

# Configure logging
logger = logging.getLogger(__name__)

class AstrologyApiClient:
    def __init__(self, base_url=settings.ASTRO_BASE_URL, version="v1", provider=settings.ASTRO_PROVIDER ):
        """
        Initializes the AstrologyApiClient with the given API version.
        """
        self.base_url = f"{base_url}/{version}"
        
        if provider == settings.ASTRO_PROVIDER:
            self.api_key = self._generate_api_key(settings.ASTRO_USER_ID, settings.ASTRO_API_KEY)
        elif provider == settings.ASTROSURE_PROVIDER:
            self.api_key = settings.ASTROSURE_API_KEY
            
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": self.api_key,
        }

    def _generate_api_key(self, user_id, api_key):
        """
        Generates a base64 encoded API key for authentication.
        """
        token = f"{user_id}:{api_key}"
        encoded_token = base64.b64encode(token.encode()).decode()
        return f"Basic {encoded_token}"

    def get(self, endpoint, params=None):
        """
        Makes a GET request to the specified endpoint.
        """
        return self._make_request("GET", endpoint, params=params)

    def post(self, endpoint, data=None):
        """
        Makes a POST request to the specified endpoint.
        """
        return self._make_request("POST", endpoint, data=data)

    def put(self, endpoint, data=None):
        """
        Makes a PUT request to the specified endpoint.
        """
        return self._make_request("PUT", endpoint, data=data)

    def delete(self, endpoint, data=None):
        """
        Makes a DELETE request to the specified endpoint.
        """
        return self._make_request("DELETE", endpoint, data=data)

    def _make_request(self, method, endpoint, params=None, data=None):
        """
        Makes an HTTP request using the specified method.
        Handles errors and logs appropriately.
        """
        start_time = time.time()
        url = f"{self.base_url}/{endpoint}"
        try:
            response = requests.request(
                method,
                url,
                headers=self.headers,
                params=params,
                json=data
            )
            print(f"==>> response text: {response.text}")
            print(f"==>> response: {response}")
            response.raise_for_status()  # Raise an exception for HTTP errors
            return self._handle_response(response)
        except HTTPError as http_err:
            self._log_and_notify(url=url, method=method, headers=self.headers, params=params, data=data, message=f"HTTP error occurred: {http_err}")
        except RequestException as req_err:
            self._log_and_notify(url=url, method=method, headers=self.headers, params=params, data=data, message=f"Request error occurred: {req_err}")
        except Exception as err:
            self._log_and_notify(url=url, method=method, headers=self.headers, params=params, data=data, message=f"An error occurred: {err}")
        finally:
            self.execution_timer(start_time, f"AstrologyApiClient {url}")
        return None, False

    def _handle_response(self, response):
        """
        Handles the HTTP response.
        Logs errors and returns the JSON response and success status.
        """
        if response.status_code in range(200, 299):
            return response, True #.json()
        else:
            self._log_and_notify(response=response)
            return response, False #.json()

    def execution_timer(self, start_time, message="Line's of Code execution timer"):
        """
        This function logs the execution time of an API request.
        """
        # API Timing Loggers
        end_time = time.time()
        
        duration = end_time - start_time
        milliseconds = int(duration * 1000)
        microseconds = int(duration * 1000000)
        
        execution_timer = f" ===> TOTAL EXECUTION TIME :: {message} | " \
                    f"Start Time: {start_time} | " \
                    f"End Time: {end_time} | " \
                    f"Duration: {duration:4f} seconds, {milliseconds} milliseconds, {microseconds} microseconds"
        
        pretty_print(execution_timer)
        logger.debug(execution_timer)
    
    def dict_to_base64(self, input_dict):
        # Convert the dictionary to a JSON string
        json_str = json.dumps(input_dict)
        # Encode the JSON string as bytes
        json_bytes = json_str.encode('utf-8')
        # Encode the bytes to Base64
        base64_bytes = base64.b64encode(json_bytes)
        # Convert Base64 bytes back to a string
        base64_str = base64_bytes.decode('utf-8')
        return base64_str

    def base64_to_dict(self, base64_str):
        # Decode the Base64 string to bytes
        base64_bytes = base64_str.encode('utf-8')
        json_bytes = base64.b64decode(base64_bytes)
        # Decode the bytes to a JSON string
        json_str = json_bytes.decode('utf-8')
        # Convert the JSON string to a dictionary
        output_dict = json.loads(json_str)
        return output_dict

    def _log_and_notify(self, url=None, method=None, headers=None, params=None, data=None, response=None, message=None):
        """
        Logs an error message and sends an email notification.
        """
        logger.error(message)

        if response is not None:
            subject = f"Astrology API Failure Notification: {response.request.method} {response.url}"
            message = f"""
            An Astrology API request has failed on `{settings.STAGE_SERVICE.upper()}` service, `{settings.STAGE_SETUP.upper()}` environment.

            URL: {response.url}
            Method: {response.request.method}
            Headers: {self.dict_to_base64(str(response.request.headers))}
            Status Code: {response.status_code}
            Params: {params}
            Data: {data}
            Response Text: {response.text}
            Exception Text: 
            """
        else:
            subject = f"Astrology API Failure Notification: {method} {url}"
            message = f"""
            An Astrology API request has failed on `{settings.STAGE_SERVICE.upper()}` service, `{settings.STAGE_SETUP.upper()}` environment.

            URL: {url}
            Method: {method}
            Headers: {self.dict_to_base64(str(headers))}
            Status Code: 
            Params: {params}
            Data: {data}
            Response Text: 
            Exception Text: {message}
            """
        recipient_list = settings.ADMIN_EMAIL  # Add the email addresses of the recipients here
        email_service_manager_object = EmailServiceManager()
        email_service_manager_object.dispatch_email(subject, recipient_list, message=message)
