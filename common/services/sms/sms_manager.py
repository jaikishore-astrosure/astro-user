from django.conf import settings
from django.utils.translation import gettext as _
import traceback
import requests
import json

class SMSServiceManager:
    
    def __init__(self):
       
        self.auth_token = settings.SMS_API_AUTH_TOKEN_KEY
        print('self.auth_token: ', self.auth_token)
        self.dlt_entity_id = settings.DLT_ENTITY_ID
        print('self.dlt_entity_id : ', self.dlt_entity_id )
        self.dlt_template_id = settings.DLT_TEMPLATE_ID
        print('self.dlt_template_id: ', self.dlt_template_id)


    def _prepare_headers(self):
        print('__prepare_headers')
        return {
            'Content-Type': 'application/json',
            'Authorization': f'Basic {self.auth_token}'
        }


    def send_sms(self, sender, recipient_number, message_body):
        print('message_body: ', message_body)
        print('send_sms:')
        print('recipient_number: ', recipient_number)
        
        # try:
            
        headers = self._prepare_headers()
        print('headers: ', headers)

        url = "https://sms.byteplusapi.com/sms/openapi/send_sms"

        mobile_number = ','.join(recipient_number)
        print('mobile_number: ', mobile_number)
        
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
        print('payload: ', payload)
        
        print('\n\npayload: ', payload)
        print('\n\n')

        response = requests.request("POST", url, headers=headers, data=payload)

        print(response.text)
        
        return True, response
        
        # except Exception as e:
        #     # Handle exceptions here
        #     # You can log the error, raise a custom exception, or return an error message
        #     # For now, we'll just print the error message
        #     print(f"An error occurred: {str(e)}")
        #     return False, _(f'Exception: {str(e)}')


