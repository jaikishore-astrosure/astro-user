from django.conf import settings
from karix import ApiClient
# from karix.exceptions import KarixException
from django.utils.translation import gettext as _
import traceback

class SMSServiceManager:
    """
    A class to manage the Karix SMS service.

    Attributes:
    - account_sid (str): The Karix account SID.
    - auth_token (str): The Karix auth token.
    """

    def __init__(self, account_sid=None, auth_token=None):
        """
        Initialize the KarixSMSManager with the account SID and auth token.

        Args:
        - account_sid (str): The Karix account SID. Defaults to settings.KARIX_ACCOUNT_SID.
        - auth_token (str): The Karix auth token. Defaults to settings.KARIX_AUTH_TOKEN.
        """
        self.account_sid = account_sid or settings.KARIX_ACCOUNT_SID
        self.auth_token = auth_token or settings.KARIX_AUTH_TOKEN
        self.client = KarixClient(account_sid=self.account_sid, auth_token=self.auth_token)

    def send_sms(self, recipient_number, subject, message_body, sender_id=None):
        """
        Send an SMS message using the Karix client.

        Args:
        - message_body (str): The message body.
        - subject (str): The subject.
        - sender_id (str): The sender ID or number. Defaults to settings.KARIX_SMS_SENDER_ID.
        - recipient_number (str): The recipient number.

        Returns:
        - dict: The response from the Karix API.
        """
        try:
            
            sender_id = sender_id or settings.KARIX_SENDER_ID
            
            response = self.client.messages.create(
                from_=sender_id,
                to=recipient_number,
                subject=subject,
                body=message_body
            )
            
            return True, response
        except KarixException as e:
            # Handle Karix exceptions
            traceback.print_exc()  # Print traceback for debugging
            return None, _(f'Karix Exception: {str(e)}')
        except Exception as e:
            # Handle exceptions here
            # You can log the error, raise a custom exception, or return an error message
            # For now, we'll just print the error message
            print(f"An error occurred: {str(e)}")
            return False, _(f'Exception: {str(e)}')


