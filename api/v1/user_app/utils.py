from django.utils import timezone
from django.conf import settings
from rest_framework import exceptions
import jwt
import time
import json
import base64
from rest_framework.authentication import get_authorization_header
from django.template.loader import render_to_string
from django.utils import timezone
from common.services import VaultServiceManager, EmailServiceManager, SMSServiceManager
from config import Constants
from icecream import ic as pretty_print

from common.utils import get_language_config

def dict_to_base64(input_dict):
    # Convert the dictionary to a JSON string
    json_str = json.dumps(input_dict)
    # Encode the JSON string as bytes
    json_bytes = json_str.encode('utf-8')
    # Encode the bytes to Base64
    base64_bytes = base64.b64encode(json_bytes)
    # Convert Base64 bytes back to a string
    base64_str = base64_bytes.decode('utf-8')
    return base64_str


def base64_to_dict(base64_str):
    # Decode the Base64 string to bytes
    base64_bytes = base64_str.encode('utf-8')
    json_bytes = base64.b64decode(base64_bytes)
    # Decode the bytes to a JSON string
    json_str = json_bytes.decode('utf-8')
    # Convert the JSON string to a dictionary
    output_dict = json.loads(json_str)
    return output_dict


def prepare_jwt_data_handler(token_hash, token_secret_path, expiry, jwt_type, registration_required=None, idx=None, **extra_params):
    prepare_jwt_data = {
        "token_key": token_hash,
        "id": idx,
        "path": token_secret_path,
        "expiry": int(expiry),
        "type": jwt_type,
        "iat": int(timezone.now().timestamp())
    }
    
    prepare_jwt_data.update(extra_params)

    if registration_required != None:
        prepare_jwt_data["registration_required"] = registration_required

    return prepare_jwt_data


def create_jwt_token(payload, private_key=settings.RSA_PRIVATE_KEY):
    """
    Create a JWT token using RS512 algorithm.

    Args:
        payload (dict): The payload to be included in the token.
        private_key (str): The private key used for signing the token.

    Returns:
        str: The generated JWT token.
    """
    token = jwt.encode(payload, private_key, algorithm='RS512')
    return token


def extract_token(request):
    auth = get_authorization_header(request).split()
    token_position = 1
    token = auth[token_position].decode()
    return token


def extract_jwt_payload(token, public_key=settings.RSA_PUBLIC_KEY):
        """
        Extract the payload from a JWT token.

        Args:
            token (str): The JWT token.
            public_key (str): The public key used for verifying the token's signature.

        Returns:
            dict: The payload extracted from the token.
        """
        try:
            payload = jwt.decode(token, public_key, algorithms=['RS512'])
        except jwt.exceptions.DecodeError:
            raise exceptions.AuthenticationFailed('Inavlid token')
        
        expiry_timestamp = payload["expiry"]
        current_timestamp = round(time.time())
        
        if int(expiry_timestamp) < current_timestamp:
            raise exceptions.AuthenticationFailed('Token expired')
        
        return payload

def authenticate(user_id, raw_password=None, admin=False):
    pretty_print('user_id: ', user_id)
    # check if already a token hash exists and within expiry then re-use
    vault_manager_object = VaultServiceManager()
    login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes = vault_manager_object.validate_user(request_type_login=True, user_id=user_id, raw_password=raw_password, admin=admin)
    pretty_print('xxxxxxxxxxxxxxx  login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes: ', login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes)
    
    if not login_success and not success and not user_blocked:
        success, token_hash, _, _ = vault_manager_object.save_token_to_vault(pretoken=None, user_id=user_id, raw_password=None, admin=False)

    return (login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes)

def send_otp_over_mail(token_hash, email_address, language='en'):
    vault_manager_object = VaultServiceManager()
    _, read_user_secret_result = vault_manager_object.fetch_vault_token(token_hash)
    
    if read_user_secret_result:
        vault_otp_code = read_user_secret_result['data']['otp']
        
        success, message = send_otp_mail(email_address, vault_otp_code, language)
        return success, message

def send_otp_over_sms(token_hash, mobile_number, language='en'):
    vault_manager_object = VaultServiceManager()
    _, read_user_secret_result = vault_manager_object.fetch_vault_token(token_hash)
    
    if read_user_secret_result:
        vault_otp_code = read_user_secret_result['data']['otp']
        
        success, message = send_otp_sms(mobile_number, vault_otp_code, language)
        return success, message

def send_otp_mail(recipient_email, vault_otp_code, language='en'):
    
    language_config = get_language_config(language=language)
    pretty_print(language_config)
    
    subject = language_config.get('email_subject_text')
    template_path = "email/otp-email-template.html"
    # Render email content
    context = {
        'otp_verification_message': language_config.get('otp_verification_message'),
        'hello_message': language_config.get('hello_message'),
        'user': language_config.get('user_message'),
        'otp_email_first_message': language_config.get('otp_email_first_message'),
        'otp_code': vault_otp_code,
        'otp_email_second_message': language_config.get('otp_email_second_message'),
        'thank_you_message': language_config.get('thank_you_message')
    }
    message = render_to_string(template_path, context)
    recipient = recipient_email
    
    email_service_manager_object = EmailServiceManager()
    
    success, message = email_service_manager_object.dispatch_email(
        subject=subject,
        recipient_list=[recipient],
        html_message=message
    )
    
    pretty_print('* * * * * * * * * * * * * * * * * * * * * * * * * * * *')
    pretty_print(success, message)
    pretty_print('* * * * * * * * * * * * * * * * * * * * * * * * * * * *')
    
    return success, message,

def send_otp_sms(mobile_number, vault_otp_code, language='en'):

    subject = Constants.SMS_SUBJECT_TEXT,
    message_body = Constants.SMS_BODY_TEXT.format(otp_code=vault_otp_code),
    
    sms_service_manager_object = SMSServiceManager()
    success, message = sms_service_manager_object.send_sms(
        recipient_number=mobile_number,
        subject=subject,
        message_body=message_body,
    )
    
    pretty_print('* * * * * * * * * * * * * * * * * * * * * * * * * * * *')
    pretty_print(success, message)
    pretty_print('* * * * * * * * * * * * * * * * * * * * * * * * * * * *')
    
    return success, message,

def send_welcome_mail(recipient_email, username, language='en'):
    
    pretty_print(recipient_email, username)
    
    language_config = get_language_config(language=language)
    pretty_print(language_config)
    
    subject = language_config.get('welcome_message_subject_text')
    # subject = Constants.WELCOME_MESSAGE_SUBJECT_TEXT
    template_path = "email/welcome-email-template.html"
    # Render email content
    
    context = {
        'successfully_signed_up_message': language_config.get('successfully_signed_up_message'),
        'dear_message': language_config.get('dear_message'),
        'user': language_config.get('user_message'),
        'welcome_email_first_message': language_config.get('welcome_email_first_message'),
        'welcome_email_second_message': language_config.get('welcome_email_second_message'),
        'thank_you_message': language_config.get('thank_you_message')
    }
    print('context: ', context)
    message = render_to_string(template_path, context)
    recipient = recipient_email
    
    email_service_manager_object = EmailServiceManager()
    
    success, message = email_service_manager_object.dispatch_email(
        subject=subject,
        recipient_list=[recipient],
        html_message=message
    )
    
    pretty_print('* * * * * * * * * * * * * * * * * * * * * * * * * * * *')
    pretty_print(success, message)
    pretty_print('* * * * * * * * * * * * * * * * * * * * * * * * * * * *')
    
    return success, message,

def send_verification_otp_mail(recipient_email, token_hash, language='en'):
    
    vault_manager_object = VaultServiceManager()
    
    otp_expiry = vault_manager_object.get_expiry_timestamp(expire_in_mins=5)
    otp = vault_manager_object.generate_random_string(length=4)
    
    status = vault_manager_object.reset_otp_and_expiry(token_hash=token_hash, otp=otp, otp_expiry=otp_expiry)
    print('XXXXX status: ', status)
    
    send_otp_mail(recipient_email, otp, language)
    
    return status
