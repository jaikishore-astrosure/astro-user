from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import threading
from django.utils import timezone
from django.conf import settings
from rest_framework import exceptions
import jwt
import time
import json
import base64
import requests
from datetime import datetime, timedelta
from rest_framework.authentication import get_authorization_header
from django.template.loader import render_to_string
from django.utils import timezone
from common.services import (VaultServiceManager, EmailServiceManager, SMSServiceManager, WhatsAppServiceManager, MongoDBServiceManager)
from config import Constants, MongoDBCollections
from bson import ObjectId
import asyncio
import httpx
from dateutil.relativedelta import relativedelta
from datetime import timezone as dt_timezone

from common.utils import get_language_config

from icecream import ic as pretty_print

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

def generate_short_key(token, length=32):
    """Generate a short hash key for quick lookup"""
    return hashlib.sha256(token.encode()).hexdigest()[:length]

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
    # check if already a token hash exists and within expiry then re-use
    vault_manager_object = VaultServiceManager()
    login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes = vault_manager_object.validate_user(request_type_login=True, user_id=user_id, raw_password=raw_password, admin=admin)
    
    if not login_success and not success and not user_blocked:
        success, token_hash, _, _ = vault_manager_object.save_token_to_vault(pretoken=None, user_id=user_id, raw_password=None, admin=False)

    return (login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes)

def send_otp_over_mail(token_hash, email_address, language='en', username=None):
    vault_manager_object = VaultServiceManager()
    _, read_user_secret_result = vault_manager_object.fetch_vault_token(token_hash)
    
    if read_user_secret_result:
        vault_otp_code = read_user_secret_result['data']['otp']
        
        success, message = send_otp_mail(email_address, vault_otp_code, language, username=username)
        return success, message

def send_otp_over_sms(token_hash, mobile_number, language='en', is_whatsapp_enabled=False):
    vault_manager_object = VaultServiceManager()
    _, read_user_secret_result = vault_manager_object.fetch_vault_token(token_hash)
    
    if read_user_secret_result:
        vault_otp_code = read_user_secret_result['data']['otp']
                
        responses = send_otp_concurrently(mobile_number, vault_otp_code, language, is_whatsapp_enabled)
        
        if isinstance(responses, list) and len(responses) == 2:
            sms_otp_response = responses[0]
            whatsapp_otp_response = responses[1]

            if sms_otp_response[0] or whatsapp_otp_response[0]:
                success = True
                message = f'{mobile_number} : OTP sent successfully'
                return success, message
            else:
                success = False
                message = '{} : OTP sent failed SMS and WhatsApp : {}, {}'.format(mobile_number, sms_otp_response[1], whatsapp_otp_response[1])
                return success, message
            
        if isinstance(responses, list) and len(responses) == 1:
            sms_otp_response = responses[0]
            if sms_otp_response[0]:
                success = True
                message = f'{mobile_number} : OTP sent successfully'
                return success, message
            
        return False, 'OTP sent failed : response : {}'.format(responses)

def send_otp_concurrently(mobile_number, otp_code, language, is_whatsapp_enabled):
    responses = []
    with ThreadPoolExecutor(max_workers=2) as executor:
        # Submit tasks to the executor
        futures = {
            executor.submit(send_otp_sms, mobile_number, otp_code, language): "sms",
        }
        
        print(f"==>> is_whatsapp_enabled: {is_whatsapp_enabled}")
        if is_whatsapp_enabled:
            futures[executor.submit(send_otp_whatsapp, mobile_number, otp_code, language)] = "whatsapp"
        
        # Collect results as they complete
        for future in as_completed(futures):
            try:
                result = future.result()  # Get the result of the task
                responses.append(result)
            except Exception as e:
                responses.append({"status": "error", "method": futures[future], "error": str(e)})
                
    return responses

def send_otp_mail(recipient_email, vault_otp_code, language='en', username=None):
    
    language_config = get_language_config(language=language)
    
    subject = language_config.get('email_subject_text').format(vault_otp_code)
    template_path = "email/otp-email-template.html"
    # Render email content
    context = {
        'otp_verification_top_image_url': language_config.get('otp_verification_top_image_url'),
        'otp_verification_message': language_config.get('otp_verification_message'),
        'namaste_greeting_message': f"{language_config.get('namaste_greeting_message')}," if not username else language_config.get('namaste_greeting_message'),
        'username': f"{username}," if username else '',
        'otp_email_first_message': language_config.get('otp_email_first_message'),
        'otp_code': vault_otp_code,
        'otp_email_second_message': language_config.get('otp_email_second_message'),
        'thank_you_message': language_config.get('thank_you_message'),
        'copy_rights_year': datetime.now().year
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
    print('send_otp_sms ------------ : ')

    # subject = Constants.SMS_SUBJECT_TEXT
    # print('subject: ', subject)
    # message_body = f"{vault_otp_code} is the OTP to login to AstroSure. Valid for next 8 minutes."
    #Constants.SMS_BODY_TEXT.format(otp_code=vault_otp_code)
    # print('message_body: ', message_body)
    
    message_body = Constants.LOGIN_OTP_SMS_BODY_TEXT.format(otp_code=vault_otp_code, valid_till=Constants.LOGIN_OTP_VALID_FOR_MINUTES)
    sender = Constants.LOGIN_OTP_SENDER
    
    sms_service_manager_object = SMSServiceManager()
    print('sms_service_manager_object: ', sms_service_manager_object)
    success, message = sms_service_manager_object.send_sms(
        sender=sender,
        recipient_number=mobile_number,
        message_body=message_body
    )
    
    print('* * * * * * * * * * * * * START SMS  * * * * * * * * * * * * * * *')
    print(success, message)
    print('* * * * * * * * * * * * * END SMS * * * * * * * * * * * * * * *')
    
    return success, message,

def send_otp_whatsapp(mobile_number, vault_otp_code, language='en'):
    print('send_otp_whatsapp ------------ : ')

    # message_body = Constants.LOGIN_OTP_SMS_BODY_TEXT.format(otp_code=vault_otp_code, valid_till=Constants.LOGIN_OTP_VALID_FOR_MINUTES)
    # sender = Constants.LOGIN_OTP_SENDER
    
    whatsapp_service_manager_object = WhatsAppServiceManager()
    response = whatsapp_service_manager_object.send_otp(recipient_number=mobile_number, otp_code=vault_otp_code)
    
    success = True if 'status' in response and response['status'] == 'success' else False
    message = response['message']
    
    print('* * * * * * * * * * * * * START WHATSAPP MESSAGE * * * * * * * * * * * * * * *')
    print(success, message)
    print('* * * * * * * * * * * * * END WHATSAPP MESSAGE * * * * * * * * * * * * * * *')
    
    return success, message,

def send_welcome_mail(recipient_email, language='en'):
    
    language_config = get_language_config(language=language)
    
    subject = language_config.get('welcome_message_subject_text')
    # subject = Constants.WELCOME_MESSAGE_SUBJECT_TEXT
    template_path = "email/welcome-email-template.html"
    # Render email content
    
    context = {
        'otp_verification_top_image_url': language_config.get('otp_verification_top_image_url'),
        'successfully_signed_up_message': language_config.get('successfully_signed_up_message'),
        'namaste_greeting_message': f"{language_config.get('namaste_greeting_message')},",
        'user': language_config.get('user_message'),
        'welcome_email_first_message': language_config.get('welcome_email_first_message'),
        'welcome_email_second_message': language_config.get('welcome_email_second_message'),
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

def send_verification_otp_mail(recipient_email, token_hash, language='en'):
    
    vault_manager_object = VaultServiceManager()
    
    otp_expiry = vault_manager_object.get_expiry_timestamp(expire_in_mins=10)
    otp = vault_manager_object.generate_random_string(length=4)
    
    status = vault_manager_object.reset_otp_and_expiry(token_hash=token_hash, otp=otp, otp_expiry=otp_expiry)
    
    success, _ = send_otp_mail(recipient_email, otp, language)
    
    return status and success

def send_verification_otp_sms(mobile_number, token_hash, language='en'):
    
    vault_manager_object = VaultServiceManager()
    
    otp_expiry = vault_manager_object.get_expiry_timestamp(expire_in_mins=10)
    otp = vault_manager_object.generate_random_string(length=4)
    
    status = vault_manager_object.reset_otp_and_expiry(token_hash=token_hash, otp=otp, otp_expiry=otp_expiry)
    
    success, _ = send_otp_sms(mobile_number, otp, language)
    
    # return True  #status and success
    return status and success

async def update_user_profile_related_information_async(user_id, profile_id, token, is_previous_login=False):
    print('11 STARTED ---------------------------')
    print('user_id, profile_id, token, is_previous_login: ', user_id, profile_id, token, is_previous_login)
    
    if is_previous_login:
        # await delete_planets_related_information(profile_id)
        await delete_insight_related_information_async(user_id, profile_id)
        
    # await update_planets_related_information(user_id, profile_id, token)
    await update_insight_related_information_async(user_id, profile_id, token)
    print('11 END ---------------------------')
    
# def update_user_profile_related_information_thread(user_id, profile_id, token):
#     # print('33 STARTED ---------------------------')
#     thread_delete_planets = threading.Thread(target=delete_planets_related_information, args=(profile_id,))
#     thread_delete_planets.start()
#     thread_update_planets = threading.Thread(target=update_planets_related_information, args=(user_id, profile_id, token,))
#     thread_update_planets.start()
#     # print('33 END ---------------------------')
    
async def delete_insight_related_information_async(user_id, profile_id):
    
    today_date = datetime.today()
    # Subtract one day to get the previous day
    previous_date = today_date - timedelta(days=1)

    # Add one day to get the next day
    next_date = today_date + timedelta(days=1)

    # Format the date
    today_date_key = today_date.strftime("%Y%m%d")
    previous_date_key = previous_date.strftime("%Y%m%d")
    next_date_key = next_date.strftime("%Y%m%d")
    
    insight_keys = [f"{profile_id}-{today_date_key}", f"{profile_id}-{previous_date_key}", f"{profile_id}-{next_date_key}"]
    
    # Connect to the DynamoDB client
    horoscope_nakshatra_prediction_collection = MongoDBCollections.HOROSCOPE_NAKSHATRA_PREDICTION_COLLECTION
    horoscope_sub_topical_prediction_collection = MongoDBCollections.HOROSCOPE_SUB_TOPICAL_PREDICTION_COLLECTION
    mongodb_service_manager_object = MongoDBServiceManager()
    
    for key in insight_keys:
        query = {
            '_id': key,
            'user_id': ObjectId(user_id)
        }
        
        await mongodb_service_manager_object.delete_document_async(collection_name=horoscope_nakshatra_prediction_collection, query=query)
        await mongodb_service_manager_object.delete_document_async(collection_name=horoscope_sub_topical_prediction_collection, query=query)
        
        # print('deleted_documents: ', deleted_documents)
    
async def update_insight_related_information_async(user_id, profile_id, token):
    BACKEND_DOMAIN_URL = settings.BACKEND_DOMAIN_URL
    
    headers = {
        'Authorization': f'Token {token}'
    }
    
    # current date only
    # current_date = datetime.now().strftime('%Y-%m-%d')
    
    # insights_urls = []
    # insights_urls = []
    # insights_urls = []
    # for insight_for in ['today']: # , 'previous', 'next'
    
    # overview_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/insights/overview/?insight_date={current_date}&profile_id={profile_id}&X_user_id={user_id}"
    predictions_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/insights/predictions/?insight_for=today&profile_id={profile_id}&X_user_id={user_id}"
    topical_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/insights/sub-topical-predictions/?insight_for=today&profile_id={profile_id}&X_user_id={user_id}"
    
    # requests.get(url=predictions_url, headers=headers)
    # requests.get(url=topical_url, headers=headers)
    
    # tasks = [fetch_data(url, headers) for url in [topical_url, predictions_url]]
    # await asyncio.gather(*tasks)
    
    tasks = [fetch_data(predictions_url, headers)]
    await asyncio.gather(*tasks)
    
    await asyncio.sleep(0.5)
    
    tasks = [fetch_data(topical_url, headers)]
    await asyncio.gather(*tasks)
    
    # tasks = [fetch_data(overview_url, headers)]
    # await asyncio.gather(*tasks)
    # print('\n\n --- results: ', results)
    

async def delete_planets_related_information_async(profile_id):
    
    # Connect to the DynamoDB client
    planetary_positions_birth_collection = MongoDBCollections.PLANETARY_POSITIONS_BIRTH_COLLECTION
    # planetary_positions_current_collection = MongoDBCollections.PLANETARY_POSITIONS_CURRENT_COLLECTION
    mongodb_service_manager_object = MongoDBServiceManager()
    
    query = {
        'profile_id': ObjectId(profile_id)
    }
    
    # for collection in [planetary_positions_birth_collection, planetary_positions_current_collection]:
    await mongodb_service_manager_object.delete_document_async(collection_name=planetary_positions_birth_collection, query=query)
        # print('deleted_documents: ', deleted_documents)
    
    
async  def update_planets_related_information_async(user_id, profile_id, token):
    
    BACKEND_DOMAIN_URL = settings.BACKEND_DOMAIN_URL
    
    # for planets_positions in ['birth', 'current']:
        
    api_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/planetary-positions/birth/?profile_id={profile_id}&X_user_id={user_id}"

    headers = {
        'Authorization': f'Token {token}'
    }
    
    # requests.get(url=api_url, headers=headers)
    
    tasks = [fetch_data(api_url, headers)]
    await asyncio.gather(*tasks)

async def fetch_data(url, headers):
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers, timeout=60)
            # print('response: ', dir(response))
            print(f"Fetched {url}: {response.status_code}")
            # response.raise_for_status()
            return response.json()
    except httpx.RequestError as e:
        print(f"Request error: {e}")
    except httpx.HTTPStatusError as e:
        print(f"HTTP error: {e.response.status_code}")

# ----------------- NEED IMPROVEMENT -----------------

def update_user_profile_related_information(user_id, profile_id, token):
    print('11 STARTED ---------------------------')
    print('user_id, profile_id, token, is_previous_login: ', user_id, profile_id, token)
    
    # if is_previous_login:
    #     # await delete_planets_related_information(profile_id)
    #     delete_insight_related_information(user_id, profile_id)
        
    update_insight_related_information(user_id, profile_id, token)
    update_planets_related_information(user_id, profile_id, token)
    print('11 END ---------------------------')
    
# def update_user_profile_related_information_thread(user_id, profile_id, token):
#     # print('33 STARTED ---------------------------')
#     thread_delete_planets = threading.Thread(target=delete_planets_related_information, args=(profile_id,))
#     thread_delete_planets.start()
#     thread_update_planets = threading.Thread(target=update_planets_related_information, args=(user_id, profile_id, token,))
#     thread_update_planets.start()
#     # print('33 END ---------------------------')
    
def delete_insight_related_information(user_id, profile_id):
    
    today_date = datetime.today()
    # Subtract one day to get the previous day
    previous_date = today_date - timedelta(days=1)

    # Add one day to get the next day
    next_date = today_date + timedelta(days=1)

    # Format the date
    today_date_key = today_date.strftime("%Y%m%d")
    previous_date_key = previous_date.strftime("%Y%m%d")
    next_date_key = next_date.strftime("%Y%m%d")
    
    insight_keys = [f"{profile_id}-{today_date_key}", f"{profile_id}-{previous_date_key}", f"{profile_id}-{next_date_key}"]
    
    # Connect to the DynamoDB client
    horoscope_nakshatra_prediction_collection = MongoDBCollections.HOROSCOPE_NAKSHATRA_PREDICTION_COLLECTION
    horoscope_sub_topical_prediction_collection = MongoDBCollections.HOROSCOPE_SUB_TOPICAL_PREDICTION_COLLECTION
    mongodb_service_manager_object = MongoDBServiceManager()
    
    for key in insight_keys:
        query = {
            '_id': key,
            'user_id': ObjectId(user_id)
        }
        
        mongodb_service_manager_object.delete_document(collection_name=horoscope_nakshatra_prediction_collection, query=query)
        mongodb_service_manager_object.delete_document(collection_name=horoscope_sub_topical_prediction_collection, query=query)
        
        # print('deleted_documents: ', deleted_documents)
    
def update_insight_related_information(user_id, profile_id, token):
    BACKEND_DOMAIN_URL = settings.BACKEND_DOMAIN_URL
    
    headers = {
        'Authorization': f'Token {token}'
    }
    
    # current date only
    # current_date = datetime.now().strftime('%Y-%m-%d')
    
    # insights_urls = []
    # insights_urls = []
    # insights_urls = []
    # for insight_for in ['today']: # , 'previous', 'next'
    
    # overview_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/insights/overview/?insight_date={current_date}&profile_id={profile_id}&X_user_id={user_id}"
    predictions_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/insights/predictions/?insight_for=today&profile_id={profile_id}&X_user_id={user_id}"
    topical_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/insights/sub-topical-predictions/?insight_for=today&profile_id={profile_id}&X_user_id={user_id}"
    
    requests.get(url=predictions_url, headers=headers)
    requests.get(url=topical_url, headers=headers)
    
    # print('\n\n --- results: ', results)
    

# def delete_planets_related_information(profile_id):
    
#     # Connect to the DynamoDB client
#     planetary_positions_birth_collection = MongoDBCollections.PLANETARY_POSITIONS_BIRTH_COLLECTION
#     # planetary_positions_current_collection = MongoDBCollections.PLANETARY_POSITIONS_CURRENT_COLLECTION
#     mongodb_service_manager_object = MongoDBServiceManager()
    
#     query = {
#         'profile_id': ObjectId(profile_id)
#     }
    
#     # for collection in [planetary_positions_birth_collection, planetary_positions_current_collection]:
#     mongodb_service_manager_object.delete_document(collection_name=planetary_positions_birth_collection, query=query)
#         # print('deleted_documents: ', deleted_documents)
    
    
def update_planets_related_information(user_id, profile_id, token):
    
    BACKEND_DOMAIN_URL = settings.BACKEND_DOMAIN_URL
    
    # for planets_positions in ['birth', 'current']:
        
    api_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/planetary-positions/birth/?profile_id={profile_id}&X_user_id={user_id}"

    headers = {
        'Authorization': f'Token {token}'
    }
    
    requests.get(url=api_url, headers=headers)


# async def fetch_data(url, headers):
#     try:
#         async with httpx.AsyncClient() as client:
#             response = await client.get(url, headers=headers, timeout=60)
#             # print('response: ', dir(response))
#             print(f"Fetched {url}: {response.status_code}")
#             # response.raise_for_status()
#             return response.json()
#     except httpx.RequestError as e:
#         print(f"Request error: {e}")
#     except httpx.HTTPStatusError as e:
#         print(f"HTTP error: {e.response.status_code}")
        
# --------------------------------------------------

class UpdateInsightsRelatedInformationAsync:

    @staticmethod
    async def update_user_profile_related_information_async(user_id, profile_id, token, is_previous_login=False):
        print('11 STARTED ---------------------------')
        print('user_id, profile_id, token, is_previous_login: ', user_id, profile_id, token, is_previous_login)
        
        if is_previous_login:
            # await delete_planets_related_information(profile_id)
            await UpdateInsightsRelatedInformationAsync.delete_insight_related_information_async(user_id, profile_id)
            
        # await update_planets_related_information(user_id, profile_id, token)
        await UpdateInsightsRelatedInformationAsync.update_insight_related_information_async(user_id, profile_id, token)
        print('11 END ---------------------------')
        

    @staticmethod
    async def delete_insight_related_information_async(user_id, profile_id):
        print('delete_insight_related_information_async: ')
        print('user_id, profile_id: ', user_id, profile_id)
        
        # today_date = datetime.today()
        # Subtract one day to get the previous day
        # previous_date = today_date - timedelta(days=1)

        # # Add one day to get the next day
        # next_date = today_date + timedelta(days=1)

        # # Format the date
        # today_date_key = today_date.strftime("%Y%m%d")
        # previous_date_key = previous_date.strftime("%Y%m%d")
        # next_date_key = next_date.strftime("%Y%m%d")
        
        # insight_keys = [f"{profile_id}-{today_date_key}", f"{profile_id}-{previous_date_key}", f"{profile_id}-{next_date_key}"]
        
        # Connect to the DynamoDB client
        # horoscope_nakshatra_prediction_collection = MongoDBCollections.HOROSCOPE_NAKSHATRA_PREDICTION_COLLECTION
        # horoscope_sub_topical_prediction_collection = MongoDBCollections.HOROSCOPE_SUB_TOPICAL_PREDICTION_COLLECTION
        horoscope_insights_sub_topical_prediction_collection = MongoDBCollections.HOROSCOPE_INSIGHTS_SUB_TOPICAL_PREDICTION_COLLECTION
        mongodb_service_manager_object = MongoDBServiceManager()
        
        # for key in insight_keys:
        query = {
            'user_id': ObjectId(user_id),
            'profile_id': ObjectId(profile_id)
        }
        print('query: ', query)
        
        deleted = await mongodb_service_manager_object.delete_document_async(collection_name=horoscope_insights_sub_topical_prediction_collection, query=query)
        print('deleted: ', deleted)
        # await mongodb_service_manager_object.delete_document_async(collection_name=horoscope_sub_topical_prediction_collection, query=query)
        
        # print('deleted_documents: ', deleted_documents)
    
    @staticmethod
    async def update_insight_related_information_async(user_id, profile_id, token):
        BACKEND_DOMAIN_URL = settings.BACKEND_DOMAIN_URL
        
        headers = {
            'Authorization': f'Token {token}'
        }
        
        # current date only
        current_date = datetime.now().strftime('%Y-%m-%d')
        
        overview_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/insights/overview/?insight_date={current_date}&profile_id={profile_id}&X_user_id={user_id}"
        predictions_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/predictions/insights-and-subtopical/?insight_for=today&profile_id={profile_id}&X_user_id={user_id}"
        
        # requests.get(url=overview_url, headers=headers)
        # requests.get(url=predictions_url, headers=headers)
        
        # overview_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/insights/overview/?insight_date={current_date}&profile_id={profile_id}&X_user_id={user_id}"
        # predictions_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/insights/predictions/?insight_for=today&profile_id={profile_id}&X_user_id={user_id}"
        # topical_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/insights/sub-topical-predictions/?insight_for=today&profile_id={profile_id}&X_user_id={user_id}"
        # predictions_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/predictions/insights-and-subtopical/?insight_for=today&profile_id={profile_id}&X_user_id={user_id}"
        

        # requests.get(url=predictions_url, headers=headers)``
        # requests.get(url=topical_url, headers=headers)
        
        tasks = [fetch_data(url, headers) for url in [overview_url, predictions_url]]
        await asyncio.gather(*tasks)
        
        # tasks = [fetch_data(predictions_url, headers)]
        # await asyncio.gather(*tasks)
        
        print("BEGIN: update_chart_related_information_thread")
        thread = threading.Thread(target=UpdateInsightsRelatedInformationAsync.update_chart_related_information_thread, args=(user_id, profile_id, headers,))
        thread.start()
        print("END: update_chart_related_information_thread")
        
        # await asyncio.sleep(0.5)
        
        # tasks = [fetch_data(topical_url, headers)]
        # await asyncio.gather(*tasks)
        
        # tasks = [fetch_data(overview_url, headers)]
        # await asyncio.gather(*tasks)
        # print('\n\n --- results: ', results)
        
    @staticmethod
    def update_chart_related_information_thread(user_id, profile_id, headers):
        print('update_chart_related_information_thread: ')
    
        BACKEND_DOMAIN_URL = settings.BACKEND_DOMAIN_URL
        print("START CHARTS: update_chart_related_information_thread")
        birth_chart_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/chart/json/?chart_id=1&profile_id={profile_id}&X_user_id={user_id}"
        navamansha_chart_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/chart/json/?chart_id=2&profile_id={profile_id}&X_user_id={user_id}"
        sun_chart_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/chart/json/?chart_id=11&profile_id={profile_id}&X_user_id={user_id}"
        moon_char_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/chart/json/?chart_id=12&profile_id={profile_id}&X_user_id={user_id}"
        requests.get(url=birth_chart_url, headers=headers)
        requests.get(url=navamansha_chart_url, headers=headers)
        requests.get(url=sun_chart_url, headers=headers)
        requests.get(url=moon_char_url, headers=headers)
        print("END CHARTS: update_chart_related_information_thread")
        
    @staticmethod
    async def delete_planets_related_information_async(profile_id):
        
        # Connect to the DynamoDB client
        planetary_positions_birth_collection = MongoDBCollections.PLANETARY_POSITIONS_BIRTH_COLLECTION
        # planetary_positions_current_collection = MongoDBCollections.PLANETARY_POSITIONS_CURRENT_COLLECTION
        mongodb_service_manager_object = MongoDBServiceManager()
        
        query = {
            'profile_id': ObjectId(profile_id)
        }
        
        # for collection in [planetary_positions_birth_collection, planetary_positions_current_collection]:
        await mongodb_service_manager_object.delete_document_async(collection_name=planetary_positions_birth_collection, query=query)
            # print('deleted_documents: ', deleted_documents)
        
    @staticmethod
    async  def update_planets_related_information_async(user_id, profile_id, token):
        
        BACKEND_DOMAIN_URL = settings.BACKEND_DOMAIN_URL
        
        # for planets_positions in ['birth', 'current']:
            
        api_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/planetary-positions/birth/?profile_id={profile_id}&X_user_id={user_id}"

        headers = {
            'Authorization': f'Token {token}'
        }
        
        # requests.get(url=api_url, headers=headers)
        
        tasks = [fetch_data(api_url, headers)]
        await asyncio.gather(*tasks)

    @staticmethod
    async def fetch_data(url, headers):
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, headers=headers, timeout=60)
                # print('response: ', dir(response))
                print(f"Fetched {url}: {response.status_code}")
                # response.raise_for_status()
                return response.json()
        except httpx.RequestError as e:
            print(f"Request error: {e}")
        except httpx.HTTPStatusError as e:
            print(f"HTTP error: {e.response.status_code}")

    # ----------------- NEED IMPROVEMENT -----------------
        
        
class UpdateInsightRelatedInformationThread:
    
    
    # ----------------- NEED IMPROVEMENT -----------------

    def update_user_profile_related_information(self, user_id, profile_id, token):
        print('11 STARTED ---------------------------')
        print('user_id, profile_id, token, is_previous_login: ', user_id, profile_id, token)
        
        # if is_previous_login:
        #     # await delete_planets_related_information(profile_id)
        #     delete_insight_related_information(user_id, profile_id)
            
        self.update_insight_related_information(user_id, profile_id, token)
        # self.update_planets_related_information(user_id, profile_id, token)
        print('11 END ---------------------------')
        
    # def update_user_profile_related_information_thread(user_id, profile_id, token):
    #     # print('33 STARTED ---------------------------')
    #     thread_delete_planets = threading.Thread(target=delete_planets_related_information, args=(profile_id,))
    #     thread_delete_planets.start()
    #     thread_update_planets = threading.Thread(target=update_planets_related_information, args=(user_id, profile_id, token,))
    #     thread_update_planets.start()
    #     # print('33 END ---------------------------')
        
    def delete_insight_related_information(self, user_id, profile_id):
        
        # today_date = datetime.today()
        # # Subtract one day to get the previous day
        # previous_date = today_date - timedelta(days=1)

        # # Add one day to get the next day
        # next_date = today_date + timedelta(days=1)

        # # Format the date
        # today_date_key = today_date.strftime("%Y%m%d")
        # previous_date_key = previous_date.strftime("%Y%m%d")
        # next_date_key = next_date.strftime("%Y%m%d")
        
        # insight_keys = [f"{profile_id}-{today_date_key}", f"{profile_id}-{previous_date_key}", f"{profile_id}-{next_date_key}"]
        
        # Connect to the DynamoDB client
        # horoscope_nakshatra_prediction_collection = MongoDBCollections.HOROSCOPE_NAKSHATRA_PREDICTION_COLLECTION
        # horoscope_sub_topical_prediction_collection = MongoDBCollections.HOROSCOPE_SUB_TOPICAL_PREDICTION_COLLECTION
        horoscope_insights_sub_topical_prediction_collection = MongoDBCollections.HOROSCOPE_INSIGHTS_SUB_TOPICAL_PREDICTION_COLLECTION
        
        mongodb_service_manager_object = MongoDBServiceManager()
        
        # for key in insight_keys:
        query = {
            'user_id': ObjectId(user_id),
            'profile_id': ObjectId(profile_id)
        }
        
        mongodb_service_manager_object.delete_document(collection_name=horoscope_insights_sub_topical_prediction_collection, query=query)
        # mongodb_service_manager_object.delete_document(collection_name=horoscope_sub_topical_prediction_collection, query=query)
            
        # print('deleted_documents: ', deleted_documents)
        
    def update_insight_related_information(self, user_id, profile_id, token):
        BACKEND_DOMAIN_URL = settings.BACKEND_DOMAIN_URL
        
        headers = {
            'Authorization': f'Token {token}'
        }
        
        # current date only
        current_date = datetime.now().strftime('%Y-%m-%d')
        
        # insights_urls = []
        # insights_urls = []
        # insights_urls = []
        # for insight_for in ['today']: # , 'previous', 'next'
        
        overview_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/insights/overview/?insight_date={current_date}&profile_id={profile_id}&X_user_id={user_id}"
        # predictions_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/insights/predictions/?insight_for=today&profile_id={profile_id}&X_user_id={user_id}"
        # topical_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/insights/sub-topical-predictions/?insight_for=today&profile_id={profile_id}&X_user_id={user_id}"
        predictions_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/predictions/insights-and-subtopical/?insight_for=today&profile_id={profile_id}&X_user_id={user_id}"
        
        requests.get(url=overview_url, headers=headers)
        requests.get(url=predictions_url, headers=headers)
        
        print("START CHARTS: update_chart_related_information_thread")
        birth_chart_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/chart/json/?chart_id=1&profile_id={profile_id}&X_user_id={user_id}"
        navamansha_chart_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/chart/json/?chart_id=2&profile_id={profile_id}&X_user_id={user_id}"
        sun_chart_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/chart/json/?chart_id=11&profile_id={profile_id}&X_user_id={user_id}"
        moon_char_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/chart/json/?chart_id=12&profile_id={profile_id}&X_user_id={user_id}"
        requests.get(url=birth_chart_url, headers=headers)
        requests.get(url=navamansha_chart_url, headers=headers)
        requests.get(url=sun_chart_url, headers=headers)
        requests.get(url=moon_char_url, headers=headers)
        print("END CHARTS: update_chart_related_information_thread")
        
        # print('\n\n --- results: ', results)
        

    # def delete_planets_related_information(profile_id):
        
    #     # Connect to the DynamoDB client
    #     planetary_positions_birth_collection = MongoDBCollections.PLANETARY_POSITIONS_BIRTH_COLLECTION
    #     # planetary_positions_current_collection = MongoDBCollections.PLANETARY_POSITIONS_CURRENT_COLLECTION
    #     mongodb_service_manager_object = MongoDBServiceManager()
        
    #     query = {
    #         'profile_id': ObjectId(profile_id)
    #     }
        
    #     # for collection in [planetary_positions_birth_collection, planetary_positions_current_collection]:
    #     mongodb_service_manager_object.delete_document(collection_name=planetary_positions_birth_collection, query=query)
    #         # print('deleted_documents: ', deleted_documents)
        
        
    def update_planets_related_information(self, user_id, profile_id, token):
        
        BACKEND_DOMAIN_URL = settings.BACKEND_DOMAIN_URL
        
        # for planets_positions in ['birth', 'current']:
            
        api_url = f"{BACKEND_DOMAIN_URL}/api/v1/horoscope/planetary-positions/birth/?profile_id={profile_id}&X_user_id={user_id}"

        headers = {
            'Authorization': f'Token {token}'
        }
        
        requests.get(url=api_url, headers=headers)

def get_currency_wise_banners(data, currency, language):
    result = {"banners": {}}

    for section, section_data in data.get("banners", {}).items():
        # Check if the desired language exists
        if language in section_data:
            # Extract the banners for the specified currency (or empty list if not present)
            currency_banners = section_data[language].get(currency, [])
            result["banners"][section] = {language: currency_banners}

    return result


def get_subscription_end_date(epoch_str: str, frequency: str) -> tuple:
    # Convert epoch string to integer and adjust for milliseconds
    epoch = int(epoch_str) / 1000  # Convert from milliseconds to seconds
    
    # Convert epoch to UTC datetime
    start_date = datetime.fromtimestamp(epoch, tz=dt_timezone.utc)
    
    # Determine time delta based on frequency
    if frequency == "monthly":
        future_date = start_date + relativedelta(months=1)
    elif frequency == "quarterly":
        future_date = start_date + relativedelta(months=3)
    elif frequency == "yearly":
        future_date = start_date + relativedelta(years=1)
    elif frequency == "day":
        future_date = start_date + relativedelta(days=7)
    elif frequency == "weekly":
        future_date = start_date + relativedelta(days=7)
    else:
        raise ValueError("Invalid frequency. Choose from 'monthly', 'quarterly', or 'yearly'.")
    
    # Calculate one extra day after the subscription end date
    extra_day = future_date + timedelta(days=1)

    # Return both dates as a tuple
    # return future_date.strftime("%Y-%m-%d"), extra_day.strftime("%Y-%m-%d")
    return future_date, extra_day
