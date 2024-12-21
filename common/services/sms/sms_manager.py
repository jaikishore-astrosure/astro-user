from django.conf import settings
from django.utils.translation import gettext as _
import traceback
import requests
import json

class SMSServiceManager:
    
    def __init__(self):
        
        self.url = settings.SMS_OTP_API_URL
        # self.auth_token = settings.IND_SMS_OTP_API_AUTH_TOKEN_KEY
        # self.dlt_entity_id = settings.IND_SMS_OTP_DLT_ENTITY_ID
        # self.dlt_template_id = settings.IND_SMS_OTP_DLT_TEMPLATE_ID


    def _prepare_headers(self, auth_token):
        return {
            'Content-Type': 'application/json',
            'Authorization': f'Basic {auth_token}'
        }
    
    def identify_recipient_country(self, recipient_number):
        if recipient_number.startswith('+91'):
            self.dlt_entity_id = settings.IND_SMS_OTP_DLT_ENTITY_ID
            self.dlt_template_id = settings.IND_SMS_OTP_DLT_TEMPLATE_ID
            
            headers = self._prepare_headers(auth_token=settings.IND_SMS_OTP_API_AUTH_TOKEN_KEY)
            payload = {
                "PhoneNumbers": recipient_number,
                "From": settings.IND_SMS_SENDER_ID,
                "Extra": {
                    "DltEntityId": settings.IND_SMS_OTP_DLT_ENTITY_ID,
                    "DltTemplateId": settings.IND_SMS_OTP_DLT_TEMPLATE_ID
                }
            }
            
        else:
            headers = self._prepare_headers(auth_token=settings.INT_SMS_OTP_API_AUTH_TOKEN_KEY)
            
            payload = {
                "PhoneNumbers": recipient_number,
                "From": settings.INT_SMS_SENDER_ID
            }

        return headers, payload

    def send_sms(self, sender, recipient_number, message_body):

        try:
            
            mobile_number = ','.join(recipient_number)
            
            headers, payload = self.identify_recipient_country(mobile_number)
            
            # payload = json.dumps({
            #     "PhoneNumbers": mobile_number,
            #     "Content": message_body,
            #     "From": "ASTSUR",
            #     "Extra": {
            #         "DltEntityId": self.dlt_entity_id,
            #         "DltTemplateId": self.dlt_entity_id
            #     }
            # })
            
            # " 117456 is the OTP to login to AstroSure. Valid for next 8 minutes.",
            payload_data = json.dumps({
                **payload,
                "Content": message_body,
            })

            response = requests.request("POST", self.url, headers=headers, data=payload_data)

            print(response.text)
            
            return True, response
        
        except Exception as exception:
            # Handle exceptions here
            # You can log the error, raise a custom exception, or return an error message
            # For now, we'll just print the error message
            # Get the full error string, including the traceback
            print("================================= START EXCEPTION SMSServiceManager -> send_sms ================================")
            traceback_info = traceback.format_exc()
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"
            print('traceback_info: ', traceback_info)
            print('exception_class: ', exception_class)
            print('exception_info: ', exception_info)
            print("================================= END EXCEPTION SMSServiceManager -> send_sms ================================")
            
            print(f"An error occurred: {str(exception)}")
            return False, _(f'Exception: {str(exception)}')

