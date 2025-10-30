import sys
import os
import time
import pytz
from datetime import datetime, timezone, timedelta
from django.conf import settings

from icecream import ic as pretty_print

from common.utils.language_utils import LanguageApiClient 
from common.services.memcache import CacheServiceManager

from common.services import (
    MongoDBServiceManager,
)
from common.services import KeyDBServiceManager
from config import MongoDBCollections

from common.services import EmailServiceManager


import logging
logger = logging.getLogger(__name__)


def get_traceback_str(e):
    """
    Logs detailed information about an exception.

    Args:
        e (Exception): The exception to log.

    Logs:
        Detailed information about the exception including type, filename, and line number.
    """
    # Get exception type, value, and traceback
    exc_type, _, exc_tb = sys.exc_info()

    # Get the filename from the traceback object
    fname = os.path.basename(exc_tb.tb_frame.f_code.co_filename)

    # Log the detailed exception information
    logger_error = (
        "\n" + "*" * 50 +
        f"\nException: {str(e)}" +
        f"\nException type: {exc_type.__name__}" +
        f"\nFile name: {fname}" +
        f"\nLine number: {exc_tb.tb_lineno}" +
        "\n" + "*" * 50
    )
    logger.error(logger_error)
    pretty_print(logger_error)


def get_custom_utc_datetime():
    """
    Get the current UTC time and format it as an ISO 8601 string without the colon in the timezone offset.
    
    Returns:
        str: The current UTC time formatted as an ISO 8601 string.
    """
    # Get the current UTC time with timezone info
    current_utc_time = datetime.now(timezone.now())

    # Format the datetime as an ISO 8601 string without timezone offset
    formatted_datetime = current_utc_time.strftime('%Y-%m-%dT%H:%M:%S%z')

    return formatted_datetime


def get_expiry_timestamp(expire_in_days=None, expire_in_mins=None, expire_in_secs=None):
    """
    Calculate the expiry timestamp based on the given parameters.

    Parameters:
    expire_in_days (int, optional): The number of days until the token expires. Defaults to 15.
    expire_in_mins (int, optional): The number of minutes until the token expires. If provided, this parameter will override expire_in_days. Defaults to 10.

    Returns:
    int: The expiry timestamp in seconds since the epoch.

    Raises:
    ValueError: If both expire_in_days and expire_in_mins are None.

    Note:
    If both expire_in_days and expire_in_mins are provided, expire_in_mins will take precedence.
    """
    future_date = datetime.now()
    if expire_in_days:
        future_date = future_date + timedelta(days=expire_in_days)
    
    elif expire_in_mins:
        future_date = future_date + timedelta(minutes=expire_in_mins)
    
    elif expire_in_secs:
        future_date = future_date + timedelta(seconds=expire_in_secs)
        
    return int(round(future_date.timestamp()))


def mask_email(email):
    parts = email.split('@')
    local = parts[0]
    domain = parts[1]
    masked_local = local[0] + '*****' + local[-1]
    return masked_local + '@' + domain


def mask_mobile(mobile):
    return mobile[:2] + '*****' + mobile[-3:]


def get_language_config(language=None):
    """
    Retrieve the language configuration for the specified language.
    
    This function attempts to get the language configuration from the cache.
    If the configuration is not found in the cache, it fetches the configuration
    from an external API, stores it in the cache, and then returns it.
    
    Args:
        language (str): The language code for which to retrieve the configuration. Defaults to 'en'.
    
    Returns:
        dict: The language configuration.
    
    Raises:
        Exception: If there is an error fetching the language configuration from the API.
    """
    try:
        cache_key = f"{settings.LANGUAGE_TRANSLATION_CACHE_KEY}_{language if language else 'en'}"
        
        cache_service_manager = KeyDBServiceManager(db_index=settings.AUTH_DB_INDEX)
        language_config = cache_service_manager.get(key=cache_key)
        
        if not language_config:
            print("INFO : Fetching language config.")
            language_api = "{api_url}?language={language_code}".format(api_url=settings.LANGUAGE_TRANSLATION_ENDPOINT_URL, language_code=language)
            
            language_api_client = LanguageApiClient()
            response, success = language_api_client.get(endpoint=language_api)
            
            msg = f"""
                "URL": {language_api}
                "Method": "GET"
                "Response": {response}
                "success": {success}
                "status_code": {response.get('status_code')}
            """
            
            if success and response.get('status_code') == 200:
                language_config = response.get('body', {})
                cache_service_manager.set(key=cache_key, value=language_config)
            else:
                print(f"ERROR : Failed to fetch language config: {response}")
                _send_failure_email_notification("Failed to fetch language config", msg)
                return response
        
        print("INFO : Fetched language config for language")
        return language_config
    
    except Exception as e:
        print(f"ERROR : Error retrieving language config for language '{language}': {str(e)}")
        _send_failure_email_notification(f"Error retrieving language config for language '{language}'", str(e))
        return {}


def get_languages():
    """
    Retrieve the list of supported languages.
    
    This function attempts to get the language list from the cache.
    If the language list is not found in the cache, it fetches the language list
    from an external API, stores it in the cache, and then returns it.
    
    Returns:
        dict: A dictionary containing the list of supported languages.
    
    Raises:
        Exception: If there is an error fetching the language list from the API.
    """
    try:
        language_list_cache_key = settings.LANGUAGE_LIST_CACHE_KEY
        
        cache_service_manager = CacheServiceManager()
        
        language_list = cache_service_manager.get_cache(key=language_list_cache_key)
        
        if not language_list:
            print("INFO : Fetching language list.")
            language_api = settings.LANGUAGE_LIST_ENDPOINT_URL
            
            language_api_client = LanguageApiClient()
            response, success = language_api_client.get(endpoint=language_api)
            
            msg = f"""
                "URL": {language_api}
                "Method": "GET"
                "Response": {response}
                "success": {success}
                "status_code": {response.get('status_code')}
            """
            
            if success and response.get('status_code') == 200:
                language_list = response.get('body', {})
                cache_service_manager.set_cache(key=language_list_cache_key, value=language_list)
            else:
                print(f"ERROR : Failed to fetch language list : {response}")
                _send_failure_email_notification("Failed to fetch language list", msg)
                
                return response
        print("INFO : Successfully fetched language list.")
        return language_list
    
    except Exception as e:
        print(f"ERROR : Error retrieving language list : {str(e)}")
        _send_failure_email_notification("Error retrieving language list", str(e))
        return {}


def get_configurations():
    """
    Retrieve the configurations list from the cache or database.

    This function first attempts to get the configurations list from the cache.
    If the configurations list is not found in the cache, it fetches the list
    from the MongoDB collection, converts it to a dictionary, stores it in the cache,
    and then returns it.

    Returns:
        dict: The configurations list as a dictionary.

    Raises:
        Exception: If there is an error retrieving the configurations list from
        the database or cache.
    """
    try:
        
        configurations_list_cache_key = settings.CONFIGURATIONS_LIST_CACHE_KEY
        
        cache_service_manager = CacheServiceManager()
        
        configurations_list = cache_service_manager.get_cache(key=configurations_list_cache_key)
        
        if not configurations_list:
            print("INFO : Fetching configurations list.")
        
            configurations_collection = MongoDBCollections.CONFIGURATIONS_COLLECTION
            mongodb_service_manager_object = MongoDBServiceManager()
            
            configurations_records = mongodb_service_manager_object.list_documents(collection_name=configurations_collection)
            
            configurations_list = convert_to_dict(configurations_records)
            
            cache_service_manager.set_cache(key=configurations_list_cache_key, value=configurations_list)
            print("INFO : Successfully fetched configurations list.")
        return configurations_list
    
    except Exception as e:
        print(f"ERROR : Error retrieving configurations list : {str(e)}")
        _send_failure_email_notification("Error retrieving configurations list", str(e))
        return {}

def convert_to_dict(configurations_records):
    """
    Convert a list of dictionaries into a dictionary using '_id' as the key.

    Args:
        configurations_records (list): List of dictionaries.

    Returns:
        dict: Dictionary with '_id' values as keys.
    """
    return {record['_id']: {key: value for key, value in record.items() if key != '_id'} for record in configurations_records}

def get_client_ip(request):
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


def extract_date_components(date_string, date_format="%Y-%m-%d"):
    """
    Extracts the day, month, and year from a date string based on the provided format.
    
    Args:
        date_string (str): The date string to extract components from.
        date_format (str): The format of the date string. Default is '%Y/%m/%d'.
        
    Returns:
        tuple: A tuple containing the day, month, and year as integers.
    """
    try:
        date_object = datetime.strptime(date_string, date_format)
        return date_object.day, date_object.month, date_object.year
    except Exception as e:
        print('extract_date_components exception: ', e)
        return None, None, None


def extract_hours_minutes_24_hour(time_string):
    """
    Converts a time string in 24-hour format to returns hours and minutes separately.
    
    Args:
        time_string (str): The time string in 24-hour format (e.g., '13:30').
        
    Returns:
        tuple: A tuple containing the hours and minutes in 24-hour format as integers.
    """
    try:
        time_object = datetime.strptime(time_string, "%H:%M")
        print('time_object: ', time_object)
        return time_object.strftime("%H"), time_object.strftime("%M")
    except Exception as e:
        print('extract_hours_minutes_24_hour exception: ', e)
        return None, None


def execution_timer(start_time, message="Line's of Code execution timer"):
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
    
    print(execution_timer)
    # logger.debug(execution_timer)


# def can_update_location(timezone_name, last_update_time):        
#     import datetime
#     tz = pytz.timezone(timezone_name)
#     current_time = datetime.datetime.now(tz=tz)
#     allowed_interval = datetime.timedelta(minutes=60)  # 5-minute interval
#     if current_time - last_update_time > allowed_interval:
#         return True
#     return False

def can_update_location(timezone_name, last_update_time):
    import datetime
    import pytz

    tz = pytz.timezone(timezone_name)
    current_time = datetime.datetime.now(tz=tz)

    # Convert last_update_time to the same timezone if it is naive
    if last_update_time.tzinfo is None:
        last_update_time = tz.localize(last_update_time)

    allowed_interval = datetime.timedelta(minutes=60)  # 60-minute interval
    if current_time - last_update_time > allowed_interval:
        return True
    return False


# def _send_failure_email_notification(subject, message):
#     """
#     Logs an error message and sends an email notification.
#     """
#     logger.error(message)

#     # subject = f"Astrology API Failure Notification: {response.request.method} {response.url}"
#     message_body = f"""
#     An request has failed on `{settings.STAGE_SERVICE.upper()}` service, `{settings.STAGE_SETUP.upper()}` environment.

#     Message: {message}
#     """
    
#     recipient_list = settings.ADMIN_EMAIL  # Add the email addresses of the recipients here
#     email_service_manager_object = EmailServiceManager()
#     email_service_manager_object.dispatch_email(subject, recipient_list, message=message_body)


def _send_failure_email_notification(subject, message):
    """
    Logs an error message and sends an HTML-formatted email notification.
    """
    try:
        # Log the error
        logger.error(message)

        subject = f"{settings.STAGE_SETUP.upper()}; {subject}"

        heading = "API Failure Notification"
        if 'language' in subject.lower():
            heading = "Language API Failure Notification"
        elif 'configurations' in subject.lower():
            heading = "Configurations API Failure Notification"

        # Construct the HTML email body with inline CSS
        message_body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; background-color: #f9fafb; margin: 0; padding: 5px;">
            <div style="max-width: 600px; margin: 20px auto; background-color: #ffffff; border: 1px solid #ddd; border-radius: 8px; overflow: hidden;">
                <div style="background-color: #d9534f; color: #ffffff; padding: 20px; text-align: center;">
                    <h1 style="margin: 0; font-size: 24px;">{heading}</h1>
                </div>
                <div style="padding: 20px;">
                    <p style="font-size: 16px; color: #333333; line-height: 1.6;">
                        A request has failed on the 
                        <span style="font-weight: bold; color: #d9534f;">{settings.STAGE_SERVICE.upper()}</span> 
                        service in the 
                        <span style="font-weight: bold; color: #d9534f;">{settings.STAGE_SETUP.upper()}</span> 
                        environment.
                    </p>
                    <p style="font-size: 16px; color: #333333; line-height: 1.6;">
                        <strong>Error Message:</strong><br>
                        {message}
                    </p>
                </div>
                <div style="background-color: #f9f9f9; padding: 10px 20px; text-align: center; font-size: 12px; color: #888888;">
                    <p style="margin: 0;">
                        Please review the issue and take necessary actions.
                    </p>
                </div>
            </div>
        </body>
        </html>
        """

        # Send the email
        recipient_list = settings.ADMIN_EMAIL  # Define recipient emails in your settings
        email_service_manager_object = EmailServiceManager()
        email_service_manager_object.dispatch_email(subject, recipient_list, html_message=message_body)

        logger.info("Failure email notification sent successfully.")
    except Exception as e:
        logger.error(f"Error in sending failure email notification: {str(e)}")
