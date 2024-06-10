from django.utils.translation import gettext as _
import re
from .utils.generics import SUPPORTED_LANGUAGES
from bson import ObjectId

SUPPORTED_LANGUAGES = ['en', 'hi']  # Add other supported language codes as needed
VALID_DEVICE_TYPES = ['android', 'ios']
VALID_LOGIN_TYPES = ['twitter', 'facebook', 'instagram', 'google']
VALID_USER_TYPES = ['customer', 'admin']

class ValidationHelper:
    """
    A helper class to validate various user input fields.
    """

    @staticmethod
    def validate_language(language):
        """
        Validate the language code.

        Args:
            language (str): The language code to validate.

        Returns:
            bool: True if the language code is supported, False otherwise.
        """
        if language not in SUPPORTED_LANGUAGES:
            return False
        return True

    @staticmethod
    def validate_email(email):
        """
        Validate the email address.

        Args:
            email (str): The email address to validate.

        Returns:
            bool: True if the email address is valid, False otherwise.
        """
        email_regex = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
        if not re.match(email_regex, email):
            return False
        return True

    @staticmethod
    def validate_device_type(device_type):
        """
        Validate the device type.

        Args:
            device_type (str): The device type to validate.

        Returns:
            bool: True if the device type is valid, False otherwise.
        """
        if device_type not in VALID_DEVICE_TYPES:
            return False
        return True

    @staticmethod
    def validate_login_type(login_type):
        """
        Validate the login type.

        Args:
            login_type (str): The login type to validate.

        Returns:
            bool: True if the login type is valid, False otherwise.
        """
        if login_type not in VALID_LOGIN_TYPES:
            return False
        return True

    @staticmethod
    def validate_country_code(country_code):
        """
        Validate the country code.

        Args:
            country_code (str): The country code to validate.

        Returns:
            bool: True if the country code is valid, False otherwise.
        """
        if not country_code.startswith('+') or not country_code[1:].isdigit():
            return False
        return True

    @staticmethod
    def validate_mobile_number(mobile_number):
        """
        Validate the mobile number.

        Args:
            mobile_number (str): The mobile number to validate.

        Returns:
            bool: True if the mobile number is valid, False otherwise.
        """
        mobile_pattern = r'^[\d]+$'
        if not re.match(mobile_pattern, mobile_number):
            return False
        return True

    @staticmethod
    def validate_user_type(user_type):
        """
        Validate the user type.

        Args:
            user_type (str): The user type to validate.

        Returns:
            bool: True if the user type is valid, False otherwise.
        """
        if user_type not in VALID_USER_TYPES:
            return False
        return True

    @staticmethod
    def validate_required_fields(user_input, required_fields):
        """
        Validate the user input against the required fields.

        Args:
            user_input (dict): A dictionary containing the user input.
            required_fields (list): A list of required field names.

        Returns:
            bool: True if all required fields are present in the user input, False otherwise.
        """
        # for field in required_fields:
        #     if field not in user_input:
        #         return False
        # return True
    
        missing_fields = [field for field in required_fields if field not in user_input or not user_input[field]]
        return missing_fields

    @staticmethod
    def validate_object_id(object_id):
        try:
            object_id = ObjectId(object_id)
        except:
            return False
        return True

