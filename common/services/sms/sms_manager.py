from django.conf import settings
from django.utils.translation import gettext as _
import traceback
import requests
import json

class SMSServiceManager:
    
    def __init__(self):
        
        self.url = settings.SMS_OTP_API_URL
        self.auth_token = settings.IND_SMS_OTP_API_AUTH_TOKEN_KEY
        self.dlt_entity_id = settings.IND_SMS_OTP_DLT_ENTITY_ID
        self.dlt_template_id = settings.IND_SMS_OTP_DLT_TEMPLATE_ID


    def _prepare_headers(self):
        return {
            'Content-Type': 'application/json',
            'Authorization': f'Basic {self.auth_token}'
        }


    def send_sms(self, sender, recipient_number, message_body):

        try:
                
            headers = self._prepare_headers()


            mobile_number = ','.join(recipient_number)
            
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
            payload = json.dumps({
                "PhoneNumbers": mobile_number,
                "Content": message_body,
                "From": sender,
                "Extra": {
                    "DltEntityId": self.dlt_entity_id,
                    "DltTemplateId": self.dlt_template_id
                }
            })

            response = requests.request("POST", self.url, headers=headers, data=payload)

            print(response.text)
            
            return True, response
        
        except Exception as e:
            # Handle exceptions here
            # You can log the error, raise a custom exception, or return an error message
            # For now, we'll just print the error message
            print(f"An error occurred: {str(e)}")
            return False, _(f'Exception: {str(e)}')


