import sys
import os
from datetime import datetime, timezone, timedelta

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
    logger.info(
        "\n" + "*" * 50 +
        f"\nException: {str(e)}" +
        f"\nException type: {exc_type.__name__}" +
        f"\nFile name: {fname}" +
        f"\nLine number: {exc_tb.tb_lineno}" +
        "\n" + "*" * 50
    )


def get_custom_utc_datetime():
    """
    Get the current UTC time and format it as an ISO 8601 string without the colon in the timezone offset.
    
    Returns:
        str: The current UTC time formatted as an ISO 8601 string.
    """
    # Get the current UTC time with timezone info
    current_utc_time = datetime.now(timezone.utc)

    # Format the datetime as an ISO 8601 string without timezone offset
    formatted_datetime = current_utc_time.strftime('%Y-%m-%dT%H:%M:%S%z')

    return formatted_datetime


def get_expiry_timestamp(expire_in_days=15, expire_in_mins=10):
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
    if expire_in_days:
        future_date = datetime.now() + timedelta(days=expire_in_days)
    
    if expire_in_mins:
        future_date = datetime.now() + timedelta(minutes=expire_in_mins)
        
    return int(round(future_date.timestamp()))


def mask_email(email):
    parts = email.split('@')
    local = parts[0]
    domain = parts[1]
    masked_local = local[0] + '*****' + local[-1]
    return masked_local + '@' + domain

# masked_email = mask_email('ankit@gmail.in')
# # Output: a****t@gmail.in

def mask_mobile(mobile):
    return mobile[:2] + '*****' + mobile[-3:]

# masked_mobile = mask_mobile('12345679890')
# # Output: 12*****890

