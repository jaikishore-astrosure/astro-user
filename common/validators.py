from django.utils.translation import gettext as _
import re
from datetime import datetime
from .utils.generics import (SUPPORTED_LANGUAGES_CODE_LIST, 
                             SUPPORTED_DEVICE_TYPES, 
                             SUPPORTED_LOGIN_TYPES, 
                             SUPPORTED_USER_TYPES)
from bson import ObjectId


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
        if language not in SUPPORTED_LANGUAGES_CODE_LIST:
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
        if device_type not in SUPPORTED_DEVICE_TYPES:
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
        if login_type not in SUPPORTED_LOGIN_TYPES:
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
    def validate_pincode(pincode):
        """
        Validator function to validate Indian pincode format (6 digits).
        
        Args:
        - value (str): Pincode to validate
        
        Raises:
        - ValidationError: If pincode format is invalid
        """
        pincode_regex = r'^[1-9][0-9]{5}$'
        if not re.match(pincode_regex, str(pincode)):
            return False # raise ValidationError('Invalid pincode format. Must be 6 digits.')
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
        if user_type not in SUPPORTED_USER_TYPES:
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
        """
        Validate if the given string is a valid ObjectId.
        
        Parameters:
        str_id (str): The string to validate.
        
        Returns:
        bool: True if the string is a valid ObjectId, False otherwise.
        """
        try:
            ObjectId(object_id)
        except Exception:
            return False
        return True
    
    @staticmethod
    def convert_str_to_object_id(str_id):
        """
        Convert a string to an ObjectId.
        
        Parameters:
        str_id (str): The string representation of the ObjectId.
        
        Returns:
        ObjectId: The ObjectId if conversion is successful.
        None: If the conversion fails.
        """
        try:
            return ObjectId(str_id)
        except Exception:
            return None

    @staticmethod
    def convert_object_id_to_str(object_id):
        """
        Convert an ObjectId to a string.
        
        Parameters:
        object_id (ObjectId): The ObjectId to convert.
        
        Returns:
        str: The string representation of the ObjectId if conversion is successful.
        None: If the conversion fails.
        """
        try:
            return str(ObjectId(object_id))
        except Exception:
            return None
        
    @staticmethod
    def validate_date_string(date_string, date_format='%Y-%m-%d'):
        """
        Validate if the given date string is in the format YYYY-MM-DD.
        
        Parameters:
        date_string (str): The date string to validate.
        
        Returns:
        bool: True if the date string is valid and in the correct format, False otherwise.
        """
        try:
            datetime.strptime(date_string, date_format)
            return True
        except ValueError:
            return False