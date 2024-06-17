import base64
import requests
from django.conf import settings
from requests.exceptions import HTTPError, RequestException
import logging

# Configure logging
logger = logging.getLogger(__name__)

class LanguageApiClient:
    def __init__(self, auth_token=None):
        """
        Initializes the AstrologyApiClient with the given API version.
        """
        self.base_url = settings.LANGUAGE_DOMAIN_URL
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": auth_token,
        }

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
        url = f"{self.base_url}/{endpoint}"
        try:
            response = requests.request(
                method,
                url,
                headers=self.headers,
                params=params,
                json=data
            )
            response.raise_for_status()  # Raise an exception for HTTP errors
            return self._handle_response(response)
        except HTTPError as http_err:
            logger.error(f"HTTP error occurred: {http_err}")
        except RequestException as req_err:
            logger.error(f"Request error occurred: {req_err}")
        except Exception as err:
            logger.error(f"An error occurred: {err}")
        return None, False

    def _handle_response(self, response):
        """
        Handles the HTTP response.
        Logs errors and returns the JSON response and success status.
        """
        if response.status_code in range(200, 299):
            return response.json(), True
        else:
            logger.error(f"Failed API call: {response.status_code} - {response.text}")
            return response.json(), False
