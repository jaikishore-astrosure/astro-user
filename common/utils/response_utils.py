from rest_framework.status import (
    HTTP_200_OK,
    HTTP_400_BAD_REQUEST,
    HTTP_401_UNAUTHORIZED,
    HTTP_403_FORBIDDEN,
    HTTP_404_NOT_FOUND,
    HTTP_422_UNPROCESSABLE_ENTITY,
    HTTP_429_TOO_MANY_REQUESTS,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from rest_framework.response import Response


class ApiResponse:
    """
    A utility class for generating standardized API responses.
    """

    @staticmethod
    def success(response=None, data={}, message="Request was successfully processed."):
        """
        Generates a success response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to an empty dictionary.
            message (str, optional): The success message. Defaults to ""Request was successfully processed."".

        Returns:
            Response: A Response object with HTTP status 200.
        """
        response = response if response else Response()
        response.data = {
            "status_code": HTTP_200_OK,
            "success": True,
            "message": message,
            "body": data,
        }
        response.status_code = HTTP_200_OK
        return response

    @staticmethod
    def error(response=None, data={}, debug_info={}, message="An error occurred"):
        """
        Generates an error response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to an empty dictionary.
            message (str, optional): The error message. Defaults to "An error occurred".

        Returns:
            Response: A Response object with HTTP status 400.
        """
        response = response if response else Response()
        response.data = {
            "status_code": HTTP_400_BAD_REQUEST,
            "success": False,
            "message": message,
            "body": data,
            "debug_info": debug_info,
        }
        response.status_code = HTTP_400_BAD_REQUEST
        return response

    @staticmethod
    def not_found(
        response=None, data={}, debug_info={}, message="The resource you are looking for does not exist."
    ):
        """
        Creates a 404 Not Found response.

        Args:
            data (dict, optional): Additional data to include in the response body. Defaults to None.
            message (str, optional): Custom error message to include in the response. Defaults to "The resource you are looking for does not exist.".

        Returns:
            Response: A Response object with HTTP status 404.
        """
        response = response if response else Response()
        response.data = {
            "status_code": HTTP_404_NOT_FOUND,
            "success": False,
            "message": message,
            "body": data,
            "debug_info": debug_info,
        }

        response.status_code = HTTP_404_NOT_FOUND
        return response

    @staticmethod
    def auth_failed(response=None, data={}, debug_info={}, message="Authentication failed"):
        """
        Generates an authentication failed response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to an empty dictionary.
            message (str, optional): The authentication failed message. Defaults to "Authentication failed".

        Returns:
            Response: A Response object with HTTP status 401.
        """
        response = response if response else Response()
        response.data = {
            "status_code": HTTP_401_UNAUTHORIZED,
            "success": False,
            "message": message,
            "body": data,
            "debug_info": debug_info,
        }
        response.status_code = HTTP_401_UNAUTHORIZED
        return response

    @staticmethod
    def login_not_allowed(response=None, data={}, debug_info={}, message="Login not allowed"):
        """
        Generates a login not allowed response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to an empty dictionary.
            message (str, optional): The login not allowed message. Defaults to "Login not allowed".

        Returns:
            Response: A Response object with HTTP status 403.
        """
        response = response if response else Response()
        response.data = {
            "status_code": HTTP_403_FORBIDDEN,
            "success": False,
            "message": message,
            "body": data,
            "debug_info": debug_info,
        }
        response.status_code = HTTP_403_FORBIDDEN
        return response

    @staticmethod
    def user_blocked(response=None, data={}, debug_info={}, message="User is blocked"):
        """
        Generates a user blocked response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to None.
            message (str, optional): The user blocked message. Defaults to "User is blocked".

        Returns:
            Response: A Response object with HTTP status 403.
        """
        response = response if response else Response()
        response.data = {
            "status_code": HTTP_403_FORBIDDEN,
            "success": False,
            "message": message,
            "body": (
                data if data else {
                    "error": "The user has been blocked due to multiple failed login attempts."
                }
            ),
            # "body": (
            #     {"details": data}
            #     if data
            #     else {
            #         "details": "The user has been blocked due to multiple failed login attempts."
            #     }
            # ),
            "debug_info": debug_info,
        }
        response.status_code = HTTP_403_FORBIDDEN
        return response

    @staticmethod
    def exceeded_max_attempts(response=None, data={}, debug_info={}, message="Exceeded maximum attempts"):
        """
        Generates an exceeded maximum attempts response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to an empty dictionary.
            message (str, optional): The exceeded maximum attempts message. Defaults to "Exceeded maximum attempts".

        Returns:
            Response: A Response object with HTTP status 429.
        """
        response = response if response else Response()
        response.data = {
            "status_code": HTTP_429_TOO_MANY_REQUESTS,
            "success": False,
            "message": message,
            "body": data,
            "debug_info": debug_info,
        }
        response.status_code = HTTP_429_TOO_MANY_REQUESTS
        return response

    @staticmethod
    def internal_server_error(response=None, data={}, traceback_info='', exception_class='', exception_info='', debug_info={}, message="Internal server error"):
        """
        Generates an internal server error response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to an empty dictionary.
            message (str, optional): The internal server error message. Defaults to "Internal server error".

        Returns:
            Response: A Response object with HTTP status 500.
        """
        response = response if response else Response()
        response.data = {
            "status_code": HTTP_500_INTERNAL_SERVER_ERROR,
            "success": False,
            "message": message,
            "body": data,
            "debug_info": debug_info,
            'traceback_info': traceback_info, 
            'exception_class': exception_class, 
            'exception_info': exception_info,
        }
        response.status_code = HTTP_500_INTERNAL_SERVER_ERROR
        return response

    @staticmethod
    def validation_error(response=None, errors={}, debug_info={}, message="Validation error"):
        """
        Generates a validation error response.

        Args:
            errors (dict): The validation errors to include in the response body.
            message (str, optional): The validation error message. Defaults to "Validation error".

        Returns:
            Response: A Response object with HTTP status 422.
        """
        response = response if response else Response()
        response.data = {
            "status_code": HTTP_422_UNPROCESSABLE_ENTITY,
            "success": False,
            "message": message,
            "body": errors,
            "debug_info": debug_info,
        }
        response.status_code = HTTP_422_UNPROCESSABLE_ENTITY
        return response

    @staticmethod
    def required(response=None, data={}, debug_info={}, message="Required field missing"):
        """
        Generates a required field missing response.

        Args:
            data (dict, optional): The data to include in the response body. Defaults to None.
            message (str, optional): The required field missing message. Defaults to "Required field missing".

        Returns:
            Response: A Response object with HTTP status 400.
        """
        response = response if response else Response()
        response.data = {
            "status_code": HTTP_400_BAD_REQUEST,
            "success": False,
            "message": message,
            "body": {"required_fields": data} if data else {},
            "debug_info": debug_info,
        }
        response.status_code = HTTP_400_BAD_REQUEST
        return response
