import requests
import logging
from django.conf import settings


class WhatsAppServiceManager:
    def __init__(self, access_token : str = settings.WHATSAPP_BUSINESS_ACCESS_TOKEN, phone_number_id : str = settings.WHATSAPP_BUSINESS_PHONE_NUMBER_ID):
        
        """
        Initialize the WhatsAppService with the required credentials.
        :param access_token: The access token for the WhatsApp Business API.
        :param phone_number_id: The phone number ID for sending messages.
        """
        self.access_token = access_token
        self.phone_number_id = phone_number_id
        self.api_url = f"https://graph.facebook.com/v21.0/{self.phone_number_id}/messages"
        self.headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

        # Set up logging
        logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
        self.logger = logging.getLogger(__name__)

    def send_otp(self, recipient_number: str, otp_code: str, template_name: str = settings.WHATSAPP_BUSINESS_OTP_TEMPLATE_NAME,  language_code: str = "en_US"):
        """
        Send an OTP message using a predefined template.
        :param recipient_number: The recipient's WhatsApp phone number in international format.
        :param template_name: The name of the message template.
        :param language_code: The language code for the template (default: 'en_US').
        :return: Dictionary containing the result or error message.
        """
        
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient_number,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {
                    "code": language_code
                },
                "components": [
                    {
                        "type": "body",
                        "parameters": [
                            {
                                "type": "text",
                                "text": otp_code
                            }
                        ]
                    },
                    {
                        "type": "button",
                        "sub_type": "url",
                        "index": "0",
                        "parameters": [
                            {
                                "type": "text",
                                "text": otp_code
                            }
                        ]
                    }
                ]
            }
        }

        print('\n ===> self.api_url: ', self.api_url)
        print('\n ===> self.headers: ', self.headers)
        print('\n ===> payload: ', payload)
        
        try:
            # Log request details
            self.logger.info(f"Sending OTP to {recipient_number} using template '{template_name}'.")

            # Make the API call
            response = requests.post(self.api_url, headers=self.headers, json=payload)

            # Raise an HTTPError for bad responses (4xx and 5xx)
            response.raise_for_status()

            # Log success and return the response JSON
            self.logger.info(f"OTP sent successfully to {recipient_number}.")
            return {
                "status": "success",
                "message": f"OTP sent successfully to {recipient_number}.",
                "response": response.json(),
            }

        except requests.exceptions.HTTPError as http_err:
            # Log HTTP errors and provide a standard response
            self.logger.error(f"HTTP error occurred: {http_err}")
            return {
                "status": "error",
                "error_type": "HTTPError",
                "message": f"Failed to send OTP: {http_err}",
                "response": response.json() if response else None,
            }

        except requests.exceptions.ConnectionError as conn_err:
            # Log connection errors and provide a standard response
            self.logger.error(f"Connection error occurred: {conn_err}")
            return {
                "status": "error",
                "error_type": "ConnectionError",
                "message": "Failed to connect to the WhatsApp API. Please check your network connection.",
            }

        except requests.exceptions.Timeout as timeout_err:
            # Log timeout errors and provide a standard response
            self.logger.error(f"Timeout error occurred: {timeout_err}")
            return {
                "status": "error",
                "error_type": "TimeoutError",
                "message": "The request to the WhatsApp API timed out. Please try again later.",
            }

        except requests.exceptions.RequestException as req_err:
            # Log general request errors and provide a standard response
            self.logger.error(f"An error occurred: {req_err}")
            return {
                "status": "error",
                "error_type": "RequestException",
                "message": f"An unexpected error occurred: {req_err}",
            }

        except Exception as e:
            # Log unexpected errors and provide a standard response
            self.logger.error(f"An unexpected error occurred: {e}")
            return {
                "status": "error",
                "error_type": "Exception",
                "message": f"An unexpected error occurred: {e}",
            }

