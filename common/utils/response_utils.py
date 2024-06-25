from django.utils.translation import gettext_lazy as _
from rest_framework.status import (
    HTTP_200_OK,
    HTTP_400_BAD_REQUEST, HTTP_401_UNAUTHORIZED,
    HTTP_403_FORBIDDEN, HTTP_404_NOT_FOUND, HTTP_422_UNPROCESSABLE_ENTITY,
    HTTP_429_TOO_MANY_REQUESTS, 
    HTTP_500_INTERNAL_SERVER_ERROR
)

class ApiResponse:
    """
    A utility class for generating standardized API responses.
    """

    @staticmethod
    def success(response, data={}, message="Request was successful", status_code=HTTP_200_OK):
        print('success------------------')
        """
        Generates a success response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to an empty dictionary.
            message (str, optional): The success message. Defaults to "Request was successful".

        Returns:
            Response: A Response object with HTTP status 200.
        """
        response.data = {
            "status_code": status_code,
            "success": True,
            "message": message,
            "body": data
        }
        response.status_code = status_code
        return response
    
    @staticmethod
    def error(response, data={}, message="An error occurred", status_code=HTTP_400_BAD_REQUEST):
        """
        Generates an error response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to an empty dictionary.
            message (str, optional): The error message. Defaults to "An error occurred".

        Returns:
            Response: A Response object with HTTP status 400.
        """
        response.data = {
            "status_code": status_code,
            "success": False,
            "message": message,
            "body": data
        }
        response.status_code = status_code
        return response
    
    @staticmethod
    def not_found(response, data={}, message="The resource you are looking for does not exist.", status_code=HTTP_404_NOT_FOUND):
        """
        Creates a 404 Not Found response.

        Args:
            data (dict, optional): Additional data to include in the response body. Defaults to None.
            message (str, optional): Custom error message to include in the response. Defaults to "The resource you are looking for does not exist.".

        Returns:
            Response: A Response object with HTTP status 404.
        """

        response.data = {
                "status_code": status_code,
                "success": False,
                "message": message,
                "body": data
            }
        response.status_code = status_code
        
        return response
    
    @staticmethod
    def auth_failed(response, data={}, message="Authentication failed", status_code=HTTP_401_UNAUTHORIZED):
        """
        Generates an authentication failed response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to an empty dictionary.
            message (str, optional): The authentication failed message. Defaults to "Authentication failed".

        Returns:
            Response: A Response object with HTTP status 401.
        """
        response.data = {
            "status_code": status_code,
            "success": False,
            "message": message,
            "body": data
        }
        response.status_code = status_code
        return response
    
    @staticmethod
    def login_not_allowed(response, data={}, message="Login not allowed", status_code=HTTP_403_FORBIDDEN):
        """
        Generates a login not allowed response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to an empty dictionary.
            message (str, optional): The login not allowed message. Defaults to "Login not allowed".

        Returns:
            Response: A Response object with HTTP status 403.
        """
        response.data = {
            "status_code": status_code,
            "success": False,
            "message": message,
            "body": data
        }
        response.status_code = status_code
        return response
    
    @staticmethod
    def user_blocked(response, data={}, message="User is blocked", status_code=HTTP_403_FORBIDDEN):
        """
        Generates a user blocked response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to None.
            message (str, optional): The user blocked message. Defaults to "User is blocked".

        Returns:
            Response: A Response object with HTTP status 403.
        """
        response.data = {
            "status_code": status_code,
            "success": False,
            "message": message,
            "body": data if data else "The user has been blocked due to multiple failed login attempts."
        }
        response.status_code = status_code
        return response
    
    @staticmethod
    def exceeded_max_attempts(response, data={}, message="Exceeded maximum attempts", status_code=HTTP_429_TOO_MANY_REQUESTS):
        """
        Generates an exceeded maximum attempts response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to an empty dictionary.
            message (str, optional): The exceeded maximum attempts message. Defaults to "Exceeded maximum attempts".

        Returns:
            Response: A Response object with HTTP status 429.
        """
        response.data = {
            "status_code": status_code,
            "success": False,
            "message": message,
            "body": data
        }
        response.status_code = status_code
        return response
    
    @staticmethod
    def internal_server_error(response, data={}, message="Internal server error", status_code=HTTP_500_INTERNAL_SERVER_ERROR):
        """
        Generates an internal server error response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to an empty dictionary.
            message (str, optional): The internal server error message. Defaults to "Internal server error".

        Returns:
            Response: A Response object with HTTP status 500.
        """
        response.data = {
            "status_code": status_code,
            "success": False,
            "message": message,
            "body": data
        }
        response.status_code = status_code
        return response
    
    @staticmethod
    def validation_error(response, errors, message="Validation error", status_code=HTTP_422_UNPROCESSABLE_ENTITY):
        """
        Generates a validation error response.

        Args:
            errors (dict): The validation errors to include in the response body.
            message (str, optional): The validation error message. Defaults to "Validation error".

        Returns:
            Response: A Response object with HTTP status 422.
        """
        response.data = {
            "status_code": status_code,
            "success": False,
            "message": message,
            "body": errors
        }
        response.status_code = status_code
        return response
    
    @staticmethod
    def required(response, data={}, message="Required field missing", status_code=HTTP_400_BAD_REQUEST):
        """
        Generates a required field missing response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to None.
            message (str, optional): The required field missing message. Defaults to "Required field missing".

        Returns:
            Response: A Response object with HTTP status 400.
        """
        response.data = {
            "status_code": status_code,
            "success": False,
            "message": message,
            "body": {"required_fields": data} if data else {}
        }
        response.status_code = status_code
        return response
