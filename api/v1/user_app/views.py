import asyncio
from django.utils.translation import gettext as _
from datetime import datetime
from django.utils import timezone
import jmespath
import json
import pytz
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
import requests
import random
from pymongo import UpdateOne, UpdateMany

import threading
from concurrent.futures import ThreadPoolExecutor
from asgiref.sync import async_to_sync, iscoroutinefunction, sync_to_async

from django.conf import settings

from api.v1.user_app import serializers
from api.v1.user_app.utils import (prepare_jwt_data_handler, create_jwt_token,
                                   extract_token, extract_jwt_payload,
                                   dict_to_base64, base64_to_dict, generate_short_key,
                                   authenticate, send_otp_over_mail, send_otp_over_sms,
                                   send_welcome_mail, send_verification_otp_mail, send_verification_otp_sms,
                                   update_user_profile_related_information_async,
                                   update_user_profile_related_information,
                                   UpdateInsightsRelatedInformationAsync,
                                   UpdateInsightRelatedInformationThread, get_currency_wise_banners)

from api.v1.user_app.horoscope_utils import (
    get_advanced_panchang, get_basic_panchang)

from common.utils.mongo_utils import (save_or_get_user_device_token,
                                      check_user_exists, create_user, update_user,
                                      create_user_profile, fetch_user_profile, fetch_user_profile_async)

from common.services import (
    VaultServiceManager,
    MongoDBServiceManager,
    SocialLoginServiceManager,
    GeoIPServiceManager,
    S3ServiceManager,
    GeolocationServiceManager,
    KeyDBServiceManager,
    EmailServiceManager, # Added EmailServiceManager
    SlackServiceManager
)

from common import (
    CustomTokenAuthentication,
    OneFactorAuthentication,
    UserPermission,
    ValidationHelper
)

from rest_framework.permissions import AllowAny

from config import Constants, MongoDBCollections
from common.utils import (get_traceback_str, get_expiry_timestamp, mask_email, mask_mobile,
                          ApiResponse, CookieService, get_language_config, get_configurations,
                          VEDIC_ASTROLOGY_COUNTRIES, SUPPORTED_LOGIN_TYPES, execution_timer,
                          extract_date_components, extract_hours_minutes_24_hour, get_zodiac_sign,
                          can_update_location)

from common.decorators import log_execution_time

import time
import base64
from rest_framework import status

from bson import ObjectId
from icecream import ic as pretty_print

from astro_user_service.settings.dev import AUTH_DB_INDEX
from .models import WorldCitiesModel, GlobalBannersModel

import logging
logger = logging.getLogger(__name__)

# Create your views here.

class FeedbackAPIView(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.FeedbackSerializer

    @extend_schema(
        tags=["User Feedback"],
        description='API to submit user feedback with optional attachments.',
        summary="Submit User Feedback",
        request=serializers.FeedbackSerializer,
        responses={200: {"description": "Feedback submitted successfully."}, 400: {"description": "Bad Request"}, 500: {"description": "Internal Server Error"}}
    )
    def post(self, request, *args, **kwargs):
        response = Response()
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_id = request.user.get('id')
        # profile_id = request.user.profile_id # Assuming profile_id is available in request.user

        # Fetch user details from MongoDB
        user_profile_query = {
            "user_id": ObjectId(user_id),
            'is_primary_profile': True,
            'is_active': True
        }
        # user_profile = MongoDBServiceManager().read_document(
        #     collection_name=MongoDBCollections.USER_PROFILE_COLLECTION,
        #     query=user_profile_query
        # )
        user_profile = fetch_user_profile(query=user_profile_query)
        profile_id = str(user_profile.get('_id'))
        if not user_profile:
            return ApiResponse.not_found(response=response, message="User profile not found.")

        user_details = {
            "user_id": str(user_profile.get('user_id')),
            "user_name": user_profile.get('full_name') or user_profile.get('first_name'),
            "mobile_number": f"{user_profile.get('country_code', '')}-{user_profile.get('mobile_number')}",
            "email": user_profile.get('email')
        }

        feedback_data = serializer.validated_data
        attachments_base64_list = feedback_data.pop('attachments', [])
        
        uploaded_attachment_urls = []
        email_attachments = {}
        s3_manager = S3ServiceManager()

        for i, file_content_base64 in enumerate(attachments_base64_list):
            try:
                decoded_content = base64.b64decode(file_content_base64)
                
                # Determine content type and generate filename
                content_type = 'application/octet-stream'
                file_extension = ''
                if decoded_content.startswith(b'\x89PNG\r\n\x1a\n'):
                    content_type = 'image/png'
                    file_extension = '.png'
                elif decoded_content.startswith(b'\xFF\xD8\xFF'):
                    content_type = 'image/jpeg'
                    file_extension = '.jpeg'
                
                filename = f"attachment_{i}_{int(datetime.now().timestamp())}{file_extension}"

                attachment_url = s3_manager.upload_feedback_attachment(
                    profile_id=profile_id,
                    image_name=filename,
                    image_data=decoded_content,
                    content_type=content_type
                )
                if attachment_url:
                    uploaded_attachment_urls.append(attachment_url)
                    email_attachments[filename] = decoded_content # For email attachments
                else:
                    logger.error(f"Failed to upload attachment {filename} to S3.")
            except Exception as e:
                logger.error(f"Error processing attachment {i}: {e}")

        # Store feedback in MongoDB
        feedback_document = {
            "user_id": ObjectId(user_id),
            "profile_id": ObjectId(profile_id),
            "feedback_text_1": feedback_data.get('feedback_text_1'),
            "feedback_text_2": feedback_data.get('feedback_text_2'),
            "attachments": uploaded_attachment_urls,
            # "timestamp": datetime.now(pytz.utc)
        }

        try:
            mongodb_service_manager_object = MongoDBServiceManager()
            doc = mongodb_service_manager_object.create_document(
                collection_name=MongoDBCollections.FEEDBACK_COLLECTION,
                document=feedback_document
            )
            logger.info("Feedback stored in MongoDB successfully.")
        except Exception as e:
            logger.error(f"Failed to store feedback in MongoDB: {e}")
            return ApiResponse.internal_server_error(response=response, message="Failed to store feedback.")
        finally:
            try:
                if mongodb_service_manager_object:
                    mongodb_service_manager_object.disconnect()
            except Exception:
                pass

        self.send_slack_notification(user_profile, feedback_data, uploaded_attachment_urls)

        email_manager = EmailServiceManager()
        success, message = email_manager.send_feedback_email(
            user_details=user_details,
            feedback_data=feedback_data,
            attachments=email_attachments
        )

        if success:
            # Ensure all ObjectIds in the document are converted to strings for JSON serialization
            feedback_document_for_response = {k: str(v) if isinstance(v, ObjectId) else v for k, v in feedback_document.items()}
            return ApiResponse.success(response=response, data=feedback_document_for_response, message="Thanks for submitting the feedback")
        else:
            logger.error(f"Failed to send feedback email: {message}")
            return ApiResponse.internal_server_error(response=response, message="Failed to submit the feedback.")
        
    def send_slack_notification(self, user_profile, feedback_data, image_urls=[]):
        # Send feedback to Slack
        slack_manager = SlackServiceManager()
        slack_message = f"New feedback from {user_profile.get('full_name', 'N/A')} (User ID: {user_profile.get('user_id', 'N/A')})"
        message = f"""
        New User Feedback Received!
        
        *Name:* {user_profile.get('full_name', 'N/A')}
        *Email:* {user_profile.get('email', 'N/A')}
        *Contact Number:* {user_profile.get('country_code', '')}-{user_profile.get('mobile_number', 'N/A')}
        *Suggestion:* {feedback_data.get('feedback_text_1', 'N/A')}
        *Details:* {feedback_data.get('feedback_text_2', 'N/A')}
        """
        slack_success, slack_response_message = slack_manager.send_message(
            message_header=slack_message,
            message=message,
            images=image_urls
        )
        if not slack_success:
            logger.error(f"Failed to send Slack notification: {slack_response_message}")
        return slack_success
class BUlkUpdateUserProfileView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = None

    @extend_schema(
        tags=["User Profile"],
        description='Update user profile information.',
        summary="Bulk update User Profile",
    )
    def post(self, request, *args, **kwargs):

        try:

            total_profiles = 0
            updated_profiles = 0

            BACKEND_DOMAIN_URL = settings.BACKEND_DOMAIN_URL

            user_profile_collection = MongoDBCollections.USER_PROFILE_COLLECTION
            mongodb_service_manager_object = MongoDBServiceManager()

            projection = {
                "date_of_birth": 1,
                "birth_time": 1,
                "place_of_birth": 1,
                'user_id': 1,
                'is_active': 1
            }
            # Fetch profiles with projections
            users = mongodb_service_manager_object.list_documents(
                collection_name=user_profile_collection, projection=projection)

            total_profiles = len(users)

            # # Update each user's profile with the provided update_data
            for user in users:

                try:
                    payload = {
                        "date_of_birth": user.get('date_of_birth', {}),
                        "birth_time": user.get('birth_time', None),
                        "place_of_birth": user.get('place_of_birth', {}),
                    }

                    api_url = "{root_url}/api/v1/user/profile/?profile_id={profile_id}&X_user_id={user_id}".format(
                        root_url=BACKEND_DOMAIN_URL, profile_id=user['_id'], user_id=user['user_id'])
                    print('api_url: ', api_url)

                    headers = {
                        'Authorization': 'Token eyJhbGciOiJSUzUxMiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl9rZXkiOiIwNDQwMDM0ODMwNjU1NzkwMTgzOTE4ODcyMzcxNDYyOSIsImlkIjoiNjY3ZmY1MGExOWQ5ODE4ODY0YTRiNmNmIiwicGF0aCI6ImFzdHJvX2xvZ2luX3VzZXJfdG9rZW5fYnVja2V0LzA0NDAwMzQ4MzA2NTU3OTAxODM5MTg4NzIzNzE0NjI5IiwiZXhwaXJ5IjoxNzIyMjUzODM2LCJ0eXBlIjoiMmYiLCJpYXQiOjE3MTk2NjE4MzUsInJlZ2lzdHJhdGlvbl9yZXF1aXJlZCI6ZmFsc2V9.S-OXFWwOV6PJ9PC58jxesVw4ew4C6dY_CaiU7_m0vmKkiQL6YwVKxkS6jg6_kZ4W8yMvjD8m7dMIuJ0U4Uoum5NqLYRIi66c3gt2il08pDgyksAHzleqoLuu1uILVTbjJ61HgwK3xPtaBIwvIvgpHgZa2w6c_FpMbMl8CvSyg0YGU516iRIFHBw3LdGm9lL9fxw-RpMdN701BhPe-kM3KgOU2PuLCsfYDX4zw_pkYtA62XKfR1JtYp51ARyL3eosfs0S8Nawk54vVqb8bfLBGexao0Kj1U0xeMyf37sHCCffHkopogInNtc-ROho61mSimcsJ3nMMobXZ9LtiI59YQ'
                    }

                    response = requests.patch(
                        url=api_url, json=payload, headers=headers)

                    if response.status_code == 200:
                        updated_profiles += 1

                    print("response.status_code :", response.status_code)
                    print("response.json() :", response.json())
                except Exception as e:
                    print('Error user : ', user)
                    continue

            return Response({'message': 'User profiles updated successfully.', 'total_profiles': total_profiles, 'updated_profiles': updated_profiles}, status=status.HTTP_200_OK)

        # except Exception as e:
        #     print('Exception user : ', user)
        #     return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        except Exception as exception:
            import traceback
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"

            return ApiResponse.internal_server_error(response=response, data={'error': 'Something went wrong.', 'exception': str(exception)}, traceback_info=traceback_info, exception_class=exception_class, exception_info=exception_info)

        finally:
            try:
                if mongodb_service_manager_object:
                    mongodb_service_manager_object.disconnect()
            except Exception:
                pass


class UserLoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = serializers.UserLoginSerializer

    def fetch_required_fields(self, payload):
        # Determine required fields based on is_social_login and login_type
        required_fields = []
        if payload.get("is_social_login"):
            required_fields = [
                "user_device_token", "platform_type", "device_type",
                "default_language", "is_social_login", "login_type", "access_token"
            ]
        else:
            login_type = payload.get("login_type")
            if login_type:
                if login_type == "email":
                    required_fields = [
                        "platform_type", "device_type", "default_language",
                        "email"
                    ]
                elif login_type == "mobile_number":
                    required_fields = [
                        "platform_type", "device_type", "default_language",
                        "country_code",
                        "mobile_number"
                    ]
                else:
                    required_fields = [
                        "email or mobile_number"
                    ]
            else:
                required_fields = [
                    "platform_type", "device_type", "default_language",
                    "is_social_login", "login_type"
                ]

        return required_fields

    def get_target_credentials(self, payload):

        if payload.get("login_type") == "email":
            return payload.get("email").lower()

        elif payload.get("login_type") == "mobile_number":
            return payload.get("country_code") + payload.get("mobile_number")

        else:
            if payload.get("email"):
                return payload.get("email").lower()

            if payload.get("mobile_number"):
                return payload.get("country_code") + payload.get("mobile_number")

            if payload.get("username"):
                return payload.get("username")

    def set_astrology(self, payload, country):
        vedic_north, western = 'Vedic North', 'Western'
        if country:
            if country in VEDIC_ASTROLOGY_COUNTRIES:
                payload['default_astrology'] = vedic_north
            else:
                payload['default_astrology'] = western
        else:
            payload['default_astrology'] = vedic_north

    # @log_execution_time
    @extend_schema(
        tags=["Authentication APIs"],
        description='User Login API',
        summary="User Login API",
        responses=serializers.ResponseAuthLoginSerializer
    )
    def post(self, request, **kwargs):
        try:
            response = Response()

            payload = request.data.copy()

            # pretty_print(payload)

            login_type = payload.get("login_type")
            default_language = payload.get('default_language', 'en')

            if login_type not in SUPPORTED_LOGIN_TYPES:
                return ApiResponse.error(
                    response=response,
                    data={'error': 'Please choose a valid login type.',
                          'message': 'Unsupported login type. please choose a valid login type.'},
                    message='Unsupported login type.'
                )

            if not ValidationHelper.validate_language(default_language):
                return ApiResponse.error(
                    response=response,
                    data={'error': 'Please choose a valid language.',
                          'message': 'Unsupported language. please choose a valid language.'},
                    message='Unsupported language.'
                )

            admin_flag = payload.get("user_type") == "admin"

            if payload.get("login_type") == "mobile_number" and payload.get("mobile_number") and not ValidationHelper.validate_mobile_number(payload.get("mobile_number")):
                return ApiResponse.error(
                    response=response,
                    data={'error': 'Please enter a valid mobile number.',
                          'message': 'Invalid Mobile No. please enter a valid mobile number.'},
                    message='Invalid Mobile No.'
                )

            if payload.get("login_type") == "email" and payload.get("email") and not ValidationHelper.validate_email(payload.get("email")):
                return ApiResponse.error(
                    response=response,
                    data={'error': 'Please enter a valid Email ID.',
                          'message': 'Invalid Email ID. please enter a valid Email ID.'},
                    message='Invalid Email ID.'
                )

            required_fields = self.fetch_required_fields(payload)
            missing_fields = ValidationHelper.validate_required_fields(
                payload, required_fields)

            if missing_fields:
                return ApiResponse.error(
                    response=response,
                    data={'error': 'Please enter required field.',
                          'missing_fields': missing_fields},
                    message="Missing required fields"
                )

            registration_required = True
            target_cred = self.get_target_credentials(payload)

            user_email = payload.get("email")
            user_email = user_email.lower() if user_email else None
            payload.update({
                'email': user_email
            })

            mobile_number = payload.get("mobile_number")
            is_private_email = False

            if payload.get("is_social_login"):
                token_expiry = get_expiry_timestamp(
                    expire_in_secs=Constants.AUTH_TOKEN_EXPIRY_IN_SECONDS)

                # start_time_verify_token = time.time()
                provider = payload.get("login_type")
                access_token = payload.get("access_token")
                platform_type = payload.get("platform_type")

                social_login_result = SocialLoginServiceManager.verify_token(
                    provider, access_token, platform_type)

                if not social_login_result.get("success"):
                    return ApiResponse.auth_failed(
                        response=response,
                        data={'error': 'Social login authentication failed.',
                              'exception': social_login_result.get('message')}
                    )

                else:
                    social_login_data = social_login_result.get("data", {})
                    _id = social_login_data.get("id", None)
                    user_email = social_login_data.get("email", None)
                    mobile_number = social_login_data.get(
                        "mobile_number", None)
                    full_name = social_login_data.get("name", None)
                    first_name = social_login_data.get("name", None)
                    last_name = social_login_data.get("name", None)
                    is_private_email = social_login_data.get("is_private_email", False)

                    payload['social_user_id'] = _id
                    payload['email'] = user_email.lower(
                    ) if user_email else None
                    payload['mobile_number'] = mobile_number
                    payload['full_name'] = full_name
                    payload['first_name'] = first_name
                    payload['last_name'] = last_name

                    target_cred = user_email or mobile_number

                # execution_timer(start_time=start_time_verify_token, message="SocialLoginServiceManager verify_token")
            else:
                token_expiry = get_expiry_timestamp(expire_in_mins=10)

            if not (user_email or mobile_number):
                return ApiResponse.error(response=response, data={"error": "Email or Contact Number is mandatory"}, message="Email or Contact Number is mandatory")

            # start_time_check_user_exists = time.time()
            record = check_user_exists(
                user_email, mobile_number, login_type=login_type)
            
            if not record and is_private_email:
                return ApiResponse.error(response=response, data={"error": "Email permission is mandatory"}, message="Email permission is mandatory")

            # pretty_print(record)

            # execution_timer(start_time=start_time_check_user_exists, message="MongoDB call check_user_exists")

            is_previous_login = False

            if record:
                # start_time_fetch_user_profile = time.time()
                user_id = str(record["_id"])
                projection = {'default_language': 1,
                              'is_previous_login': 1, 'first_name': 1}
                query = {
                    "user_id": ObjectId(user_id),
                    'is_primary_profile': True,
                    'is_active': True
                }
                user_profile = fetch_user_profile(
                    query=query, projection=projection)

                if not user_profile:
                    return ApiResponse.error(response=response, data={"error": "User profile not found"}, message="User profile not found")

                default_language = user_profile.get("default_language")
                is_previous_login = user_profile.get(
                    'is_previous_login', False)
                # execution_timer(start_time=start_time_fetch_user_profile, message="MongoDB call fetch_user_profile")

            language_config = get_language_config(language=default_language)

            prepare_jwt_data = None
            token_hash = None
            user_blocked = False

            country_code = payload.get("country_code")

            is_whatsapp_enabled = payload.get("is_whatsapp_enabled", False)

            extra_secret_data = {
                'target_cred': target_cred,
                'is_social_login': payload.get("is_social_login"),
                'login_type': payload.get("login_type"),
                'social_user_id': payload.get("social_user_id"),
                'mobile_number': payload.get("mobile_number"),
                'country_code': country_code,
                'email': payload.get("email").lower() if payload.get("email") else None,
                'is_verified': False,
                'is_active': True
            }

            user_payload = {
                'user_device_token': payload.get("user_device_token"),
                'platform_type': payload.get("platform_type"),
                'device_type': payload.get("device_type"),
                'access_token': payload.get("access_token"),
                'is_whatsapp_enabled': is_whatsapp_enabled,
                'is_welcome_message_sent': False
            }
            user_payload.update(extra_secret_data)

            if not record:
                print(" ==> Processing for fresh user...")

                payload['current_location'] = {}
                country_name = None

                # geoip_service_manager_object = GeoIPServiceManager()

                # ip_address = geoip_service_manager_object.get_client_ip(request)
                # print('ip_address: ', ip_address)

                # success, geolocation = geoip_service_manager_object.get_location(ip_address)

                # True {'country': 'India', 'country_code': 'IN', 'region': 'Karnataka', 'city': 'Bengaluru', 'latitude': 12.9634, 'longitude': 77.5855, 'postal_code': '560008'}

                # if success and geolocation:
                #     payload['current_location'] = geolocation
                #     country_name = geolocation.get("country", None)

                # payload['ip_address'] = ip_address

                self.set_astrology(payload=payload, country=country_name)

                # start_time_init_vault = time.time()
                vault_manager_object = VaultServiceManager()
                # execution_timer(start_time=start_time_init_vault, message="Init VaultServiceManager")

                if payload.get("is_social_login"):
                    user_payload['is_verified'] = extra_secret_data['is_verified'] = True
                    # start_time_create_user = time.time()
                    new_user_id = str(create_user(user_payload))
                    # execution_timer(start_time=start_time_create_user, message="MongoDB call create_user")

                    parsed_date = datetime.fromisoformat(str(timezone.now()))
                    date_of_join = parsed_date.strftime("%B %d, %Y")

                    user_profiles_payload = {
                        'user_id': ObjectId(new_user_id),
                        'full_name': payload.get('full_name'),
                        'first_name': payload.get('first_name'),
                        'last_name': payload.get('last_name'),
                        'username': None,
                        'gender': None,
                        'date_of_birth': None,
                        'birth_time': None,
                        'place_of_birth': {},
                        'current_location': payload.get("location", {}),
                        'ip_address': payload.get("ip_address"),
                        'mobile_number': payload.get("mobile_number"),
                        'is_whatsapp_enabled': is_whatsapp_enabled,
                        'country_code': country_code,
                        'email': payload.get("email").lower() if payload.get("email") else None,
                        'default_language': default_language,
                        'default_astrology': payload.get("default_astrology"),
                        'date_of_join': date_of_join,
                        'is_primary_profile': True,
                        'is_active': True
                    }
                    # start_time_create_user_profile = time.time()
                    new_user_profile_id = str(
                        create_user_profile(user_profiles_payload))
                    # execution_timer(start_time=start_time_create_user_profile, message="MongoDB call create_user_profile")

                    registration_required = False
                    target_cred = new_user_id
                    extra_secret_data['target_cred'] = target_cred

                    # start_time_save_token_to_vault = time.time()
                    success, token_hash, token_secret_path, expiry = vault_manager_object.save_token_to_vault(
                        pretoken=None, user_id=new_user_id, raw_password=None, admin=admin_flag, **extra_secret_data)
                    # execution_timer(start_time=start_time_save_token_to_vault, message="Social login Save token to vault")

                    # start_time_prepare_2f_jwt_token = time.time()
                    jwt_type = "2f"
                    prepare_jwt_data = prepare_jwt_data_handler(
                        token_hash=token_hash,
                        token_secret_path=token_secret_path,
                        expiry=expiry,
                        jwt_type=jwt_type,
                        registration_required=registration_required,
                        idx=target_cred
                    )
                    # execution_timer(start_time=start_time_prepare_2f_jwt_token, message="Call prepare_jwt_data_handler 2f token")
                else:
                    user_id = target_cred

                    # start_time_save_token_to_vault = time.time()
                    print(f"==>> extra_secret_data: {extra_secret_data}")
                    print(f"==>> user_id: {user_id}")
                    print(f"==>> admin_flag: {admin_flag}")
                    success, token_hash, token_secret_path, expiry = vault_manager_object.save_token_to_vault(
                        pretoken=None, user_id=user_id, raw_password=None, admin=admin_flag, **extra_secret_data)
                    # execution_timer(start_time=start_time_save_token_to_vault, message="Normal login Save token to vault")

                    # start_time_prepare_1f_jwt_token = time.time()
                    jwt_type = "1f"
                    prepare_jwt_data = prepare_jwt_data_handler(
                        token_hash=token_hash,
                        token_secret_path=token_secret_path,
                        expiry=token_expiry,
                        jwt_type=jwt_type,
                        registration_required=registration_required,
                        idx=target_cred,
                        payload=dict_to_base64(payload)
                    )
                    # execution_timer(start_time=start_time_prepare_1f_jwt_token, message="Call prepare_jwt_data_handler 1f token")

                    # start_time_send_otp = time.time()
                    if login_type == "email":
                        success, message = send_otp_over_mail(
                            token_hash=token_hash, email_address=target_cred, language=default_language)
                    elif login_type == "mobile_number":
                        mobile_number_with_country_code = [target_cred]
                        success, message = send_otp_over_sms(
                            token_hash=token_hash, mobile_number=mobile_number_with_country_code, language=default_language, is_whatsapp_enabled=is_whatsapp_enabled)
                    # execution_timer(start_time=start_time_send_otp, message=f"Call send_otp_over_{login_type}")
            else:
                print(" ==> Processing for existing user...")
                user_id = str(record["_id"])

                registration_required = False
                # start_time_authenticate_vault = time.time()
                login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes = authenticate(
                    user_id=user_id, raw_password=None, admin=admin_flag)
                # execution_timer(start_time=start_time_authenticate_vault, message="call vault authenticate")

                if login_success and success and not user_blocked:

                    if not payload.get("is_social_login") and payload.get("login_type") == "email":
                        # start_time_send_otp = time.time()
                        success, message = send_otp_over_mail(
                            token_hash=token_hash, email_address=target_cred, language=default_language, username=user_profile.get('first_name'))
                        # execution_timer(start_time=start_time_send_otp, message="Call send_otp_over_mail")

                    # start_time_send_otp = time.time()
                    if not payload.get("is_social_login") and payload.get("login_type") == "mobile_number":

                        mobile_number_with_country_code = [f"{target_cred}"]
                        # print('mobile_number_with_country_code: ', mobile_number_with_country_code)
                        success, message = send_otp_over_sms(
                            token_hash=token_hash, mobile_number=mobile_number_with_country_code, language=default_language, is_whatsapp_enabled=is_whatsapp_enabled)

                    # execution_timer(start_time=start_time_send_otp, message=f"Call send_otp_over_{login_type}")

                    if payload.get("is_social_login"):
                        # start_time_prepare_2f_jwt_token = time.time()
                        jwt_type = "2f"
                        target_cred = user_id
                        prepare_jwt_data = prepare_jwt_data_handler(
                            token_hash=token_hash,
                            token_secret_path=token_secret_path,
                            expiry=token_expiry,
                            jwt_type=jwt_type,
                            registration_required=registration_required,
                            idx=target_cred
                        )
                        # execution_timer(start_time=start_time_prepare_2f_jwt_token, message="Call prepare_jwt_data_handler 2f token")
                    else:
                        # start_time_prepare_1f_jwt_token = time.time()
                        jwt_type = "1f"
                        prepare_jwt_data = prepare_jwt_data_handler(
                            token_hash=token_hash,
                            token_secret_path=token_secret_path,
                            expiry=token_expiry,
                            jwt_type=jwt_type,
                            registration_required=registration_required,
                            idx=target_cred,
                            payload=dict_to_base64(payload)
                        )
                        # execution_timer(start_time=start_time_prepare_1f_jwt_token, message="Call prepare_jwt_data_handler 1f token")

            if not user_blocked:
                # start_time_create_jwt_token = time.time()
                final_jwt_token = create_jwt_token(prepare_jwt_data)
                # execution_timer(start_time=start_time_create_jwt_token, message="Call create_jwt_token")

                # set httpOnly session cookie.
                response = CookieService.create_session_cookie(
                    response=response, key="session-id", value=final_jwt_token, expiry=token_expiry)

                if payload.get("is_social_login"):
                    message = language_config.get('login_successful_message')
                else:
                    message = language_config.get('otp_email_sent_success_message').format(mask_email(payload.get("email"))) if payload.get(
                        "login_type") == "email" else language_config.get('otp_mobile_sent_success_message').format(mask_mobile(payload.get("mobile_number")))

                response_data = {
                    'otp_block_status': user_blocked,
                    'otp_timer_duration_seconds': Constants.OTP_TIMER_DURATION_SECONDS,
                    'token': final_jwt_token,
                    'expiry': token_expiry,
                    'registration_required': registration_required,
                    'is_previous_login': is_previous_login
                }

                if not record and payload.get("is_social_login"):
                    response_data['profile_id'] = new_user_profile_id
                if record:
                    response_data['profile_id'] = str(user_profile.get('_id'))

                response = ApiResponse.success(
                    response=response, data=response_data, message=message)

                required_to_sent_welcome_message = False if record and record.get(
                    'is_welcome_message_sent') else True

                if required_to_sent_welcome_message and payload.get("is_social_login") and payload.get("email"):

                    if record:
                        user_id = record.get('_id')
                        recipient_email = record.get('email')
                    else:
                        user_id = target_cred
                        recipient_email = payload.get("email")

                    # start_time_send_welcome_mail = time.time()
                    is_success, message = send_welcome_mail(
                        recipient_email=recipient_email, language=default_language)
                    # execution_timer(start_time=start_time_send_welcome_mail, message="Call send_welcome_mail")

                    if is_success:
                        # start_time_update_user = time.time()
                        _ = update_user(user_id, payload={
                                        'is_welcome_message_sent': True})
                        # execution_timer(start_time=start_time_update_user, message="MongoDB call update_user")

                # Save device token to send notification
                if payload.get("is_social_login") and payload.get("user_device_token"):
                    user_type = payload.get("user_type", "customer")

                    # start_time_save_or_get_user_device_token = time.time()
                    # print('target_cred: ', target_cred)
                    save_or_get_user_device_token(payload.get("user_device_token"), target_cred, user_type, payload.get(
                        "platform_type"),  payload.get("device_type"))
                    # execution_timer(start_time=start_time_save_or_get_user_device_token, message="MongoDB call 2 times read/(create/update) save_or_get_user_device_token")

                    # start_time_whitelisted_tokens = time.time()
                    whitelisted_tokens_collection = MongoDBCollections.WHITELISTED_TOKENS_COLLECTION
                    mongodb_service_manager_object = MongoDBServiceManager()
                    if record:
                        user_id = record.get('_id')
                    else:
                        user_id = target_cred

                    document = {
                        "user_id": ObjectId(user_id),
                        "token": str(final_jwt_token),
                        "expiry": token_expiry,
                        "platform_type": payload.get("platform_type"),
                        "device_type": payload.get("device_type")
                    }

                    # pretty_print(document)

                    # Create whitelisted tokens
                    mongodb_service_manager_object.create_document(
                        collection_name=whitelisted_tokens_collection,
                        document=document
                    )

                    # execution_timer(start_time=start_time_whitelisted_tokens, message="MongoDB call create whitelisted_tokens")

            if not success and user_blocked and (remaining_hour > 0 or remaining_minutes > 0):

                # print('otp_block_status: ', user_blocked)
                # print('remaining_hour, remaining_minutes: ', remaining_hour, remaining_minutes)
                # print('language_config: ', language_config)

                if remaining_hour == 0 and remaining_minutes > 0:
                    blocked_error_message = language_config.get(
                        'otp_block_error_minute_message').format(remaining_minutes)
                else:
                    blocked_error_message = language_config.get(
                        'otp_block_error_message').format(remaining_hour, remaining_minutes)

                response_data = {
                    'otp_block_status': user_blocked,
                    'error': blocked_error_message
                }

                response = ApiResponse.user_blocked(
                    response=response, data=response_data, message=language_config.get('user_blocked_message'))
            # print("END of the function")
            return response

        except Exception as exception:
            import traceback
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"
            print(f"==>> traceback_info: {traceback_info}")
            print(f"==>> exception_class: {exception_class}")
            print(f"==>> exception_info: {exception_info}")

            # return ApiResponse.internal_server_error(response=response, data={'error': 'Something went wrong.', 'exception': str(exception)}, traceback_info=traceback_info, exception_class=exception_class, exception_info=exception_info)
            raise exception

        finally:
            try:
                if mongodb_service_manager_object:
                    mongodb_service_manager_object.disconnect()
            except Exception:
                pass


class ResendOTPView(APIView):
    authentication_classes = [OneFactorAuthentication]
    permission_classes = [UserPermission]
    serializer_class = None

    # @log_execution_time
    @extend_schema(
        tags=["Authentication APIs"],
        description='Resend OTP API',
        summary="Resend OTP API",
    )
    def post(self, request, **kwargs):
        try:
            response = Response()

            token = extract_token(request)
            prepare_jwt_data = extract_jwt_payload(token)
            # pretty_print('prepare_jwt_data: ', prepare_jwt_data)

            extracted_payload = prepare_jwt_data["payload"]
            extracted_payload = base64_to_dict(extracted_payload)
            default_language = extracted_payload.get('default_language', 'en')
            is_whatsapp_enabled = extracted_payload.get("is_whatsapp_enabled", False)

            # pretty_print(extracted_payload)
            extracted_payload_email = extracted_payload.get(
                "email").lower() if extracted_payload.get("email") else None
            record = check_user_exists(extracted_payload_email, extracted_payload.get(
                "mobile_number"), login_type=extracted_payload.get("login_type"))
            # pretty_print('record: ', record)

            is_previous_login = False
            if not record:
                user_id = extracted_payload_email or extracted_payload.get(
                    "mobile_number")
            else:
                user_id = str(record["_id"])

                projection = {"default_language": 1}
                query = {
                    'user_id': ObjectId(user_id),
                    'is_primary_profile': True
                }
                user_profile = fetch_user_profile(
                    query=query, projection=projection)
                # print('user_profile: ', user_profile)

                if not user_profile:
                    return ApiResponse.error(response=response, data={"error": "User profile not found"}, message="User profile not found")

                default_language = user_profile.get("default_language")

                is_previous_login = record.get('is_previous_login', False)

            language_config = get_language_config(language=default_language)

            login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes = authenticate(
                user_id=user_id, raw_password=None, admin=False)

            if login_success and success and not user_blocked:

                token_expiry = get_expiry_timestamp(expire_in_mins=10)

                if extracted_payload.get("login_type") == "email":
                    # pretty_print('Sending email notification')
                    send_otp_over_mail(token_hash, extracted_payload.get(
                        "email").lower(), language=default_language)

                elif extracted_payload.get("login_type") == "mobile_number":
                    # pretty_print('Sending sms mobile notification')
                    mobile_number_with_country_code = [extracted_payload.get(
                        "country_code") + extracted_payload.get("mobile_number")]
                    send_otp_over_sms(
                        token_hash, mobile_number_with_country_code, language=default_language,is_whatsapp_enabled=is_whatsapp_enabled)

                prepare_new_jwt_data = prepare_jwt_data_handler(
                    token_hash=prepare_jwt_data["token_key"],
                    token_secret_path=prepare_jwt_data["path"],
                    # prepare_jwt_data["expiry"] + (60 * 10),
                    expiry=token_expiry,
                    jwt_type=prepare_jwt_data["type"],
                    registration_required=prepare_jwt_data["registration_required"],
                    idx=prepare_jwt_data["id"],
                    payload=dict_to_base64(extracted_payload)
                )

                final_jwt_token = create_jwt_token(prepare_new_jwt_data)

                message = language_config.get('otp_email_sent_success_message', '').format(mask_email(extracted_payload.get("email", '').lower())) if extracted_payload.get(
                    "login_type") == "email" else language_config.get('otp_mobile_sent_success_message').format(mask_mobile(extracted_payload.get("mobile_number", '')))

                response = CookieService.create_session_cookie(
                    response=response, key="session-id", value=final_jwt_token, expiry=token_expiry)

                response_data = {
                    'otp_block_status': user_blocked,
                    'otp_timer_duration_seconds': Constants.OTP_TIMER_DURATION_SECONDS,
                    'token': final_jwt_token,
                    'expiry': token_expiry,
                    'registration_required': prepare_jwt_data["registration_required"],
                    'is_previous_login': is_previous_login
                }

                response = ApiResponse.success(
                    response=response, data=response_data, message=message)

            if not success and user_blocked and (remaining_hour > 0 or remaining_minutes > 0):

                if remaining_hour == 0 and remaining_minutes > 0:
                    bloced_error_message = language_config.get(
                        'otp_block_error_minute_message').format(remaining_minutes)
                else:
                    bloced_error_message = language_config.get(
                        'otp_block_error_message').format(remaining_hour, remaining_minutes)

                response_data = {
                    'otp_block_status': user_blocked,
                    'error': bloced_error_message
                }

                response = ApiResponse.user_blocked(
                    response=response, data=response_data)

            return response
        except Exception as exception:
            import traceback
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"
            print(f"==>> traceback_info: {traceback_info}")
            print(f"==>> exception_class: {exception_class}")
            print(f"==>> exception_info: {exception_info}")

            # return ApiResponse.internal_server_error(response=response, data={'error': 'Something went wrong.', 'exception': str(exception)}, traceback_info=traceback_info, exception_class=exception_class, exception_info=exception_info)
            raise exception


class VerifyOTPView(APIView):
    authentication_classes = [OneFactorAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.UserOTPSerializer

    def _get_response_data(self, target_cred, login_success, success, otp_counter, user_block_status, expiry, message=None, token=None):

        try:

            data = {
                "status_code": 200 if login_success and success else 401,
                "success": login_success and success,
                "message": message,
                "body": {
                    "id": target_cred,
                    "otp_block_status": user_block_status,
                    "otp_counter": otp_counter,
                    "otp_max_tries": Constants.OTP_MAX_TRIES,
                    "registration_required": False,
                    'expiry': expiry,
                }
            }

            if message and (not login_success or not success):
                data["body"]["otp_error"] = message

            if token:
                data["body"]["auth_token"] = token

            return True, data,
        except Exception as e:
            print('e: ', e)
            # self.traceback_print(e)
            return False, str(e),

    def get_target_credentials(self, payload):
        if payload.get("login_type") == "email":
            return payload.get("email").lower()

        elif payload.get("login_type") == "mobile_number":
            return payload.get("country_code") + payload.get("mobile_number")

        else:
            if payload.get("email"):
                return payload.get("email").lower()

            if payload.get("mobile_number"):
                return payload.get("country_code") + payload.get("mobile_number")

            if payload.get("username"):
                return payload.get("username")

    # @log_execution_time
    @extend_schema(
        tags=["Authentication APIs"],
        description='Verify OTP API',
        summary="Verify OTP API",
        responses=serializers.ResponseOtpVerifySerializer
    )
    def post(self, request, **kwargs):

        try:

            response = Response()
            mongodb_service_manager_object = None

            token = extract_token(request)
            prepare_jwt_data = extract_jwt_payload(token)

            payload = request.data
            otp = payload.get("otp")
            target_cred = prepare_jwt_data["id"]
            token_hash = prepare_jwt_data["token_key"]

            user_block_status = False
            message = None
            final_jwt_token = None
            clone_user_profile = None

            extracted_payload = prepare_jwt_data["payload"]

            # start_time_base64_to_dict = time.time()
            extracted_payload = base64_to_dict(extracted_payload)
            # execution_timer(start_time=start_time_base64_to_dict, message="Call base64_to_dict")

            default_language = extracted_payload.get("default_language")
            extracted_payload_email = extracted_payload.get(
                "email").lower() if extracted_payload.get("email") else None

            # start_time_check_user_exists = time.time()
            record = check_user_exists(extracted_payload_email, extracted_payload.get(
                "mobile_number"), login_type=extracted_payload.get("login_type"))
            # execution_timer(start_time=start_time_check_user_exists, message="MongoDB call check_user_exists")

            is_previous_login = False
            if record:
                user_id = str(record["_id"])
                # projection = {"default_language": 1, "is_previous_login": 1}

                projection = {
                    "username": 1,
                    "first_name": 1,
                    "last_name": 1,
                    "full_name": 1,
                    "gender": 1,
                    "date_of_birth": 1,
                    "birth_time": 1,
                    "place_of_birth": 1,
                    "current_location": 1,
                    'country_code': 1,
                    "mobile_number": 1,
                    "email": 1,
                    "default_language": 1,
                    "is_previous_login": 1,
                    "default_astrology": 1,
                    "is_default": 1,
                    "is_primary_profile": 1,
                    "profile_image_url": 1,
                    "panchang_preferred_location": 1,
                    "planetary_positions_location": 1,
                    "birth_ascendant_sign": 1,
                }

                query = {
                    'user_id': ObjectId(user_id),
                    'is_primary_profile': True,
                    'is_active': True
                }

                # start_time_fetch_user_profile = time.time()
                user_profile = fetch_user_profile(
                    query=query, projection=projection)
                # execution_timer(start_time=start_time_fetch_user_profile, message="MongoDB call start_time_fetch_user_profile")
                if not user_profile:
                    return ApiResponse.error(response=response, data={"error": "User profile not found"}, message="User profile not found")

                clone_user_profile = user_profile.copy()

                default_language = user_profile.get("default_language")
                is_previous_login = user_profile.get(
                    'is_previous_login', False)

            language_config = get_language_config(language=default_language)

            # start_time_init_vault = time.time()
            vault_manager_object = VaultServiceManager()
            # execution_timer(start_time=start_time_init_vault, message="Init VaultServiceManager")

            # start_time_authenticate_otp = time.time()
            login_success, success, token_hash, token_secret_path, otp_counter, expiry, user_email, message, _, remaining_hour, remaining_minutes = vault_manager_object.authenticate_otp(
                otp=otp, token_hash=token_hash)
            # execution_timer(start_time=start_time_authenticate_otp, message="call vault authenticate_otp")

            if not login_success and otp_counter > 0:

                # if otp_counter == 1:
                #     message = language_config.get(
                #         'otp_failed_one_time_message')
                # elif otp_counter in [2, 3]:
                #     message = language_config.get('otp_failed_two_three_time_message').format(
                #         otp_counter, Constants.OTP_MAX_TRIES)
                # elif otp_counter == 4:
                #     message = language_config.get('otp_failed_four_time_message').format(
                #         otp_counter, Constants.OTP_MAX_TRIES)
                if otp_counter < Constants.OTP_MAX_TRIES:
                    message = language_config.get(
                        'Invalid_otp_please_try_again')
                else:  # ATTEMPT 5
                    user_block_status = True
                    # otp_block_error_minute_message
                    if remaining_hour == 0 and remaining_minutes > 0:
                        message = language_config.get(
                            'otp_block_error_minute_message').format(remaining_minutes)
                    else:
                        message = language_config.get('otp_block_error_message').format(
                            remaining_hour, remaining_minutes)

            elif login_success and success:

                user_payload = {
                    'user_device_token': extracted_payload.get("user_device_token"),
                    'platform_type': extracted_payload.get("platform_type"),
                    'device_type': extracted_payload.get("device_type"),
                    'access_token': extracted_payload.get("access_token"),
                    'social_user_id': None,
                    'is_welcome_message_sent': False,
                    'is_whatsapp_enabled': extracted_payload.get("is_whatsapp_enabled", False),
                    'is_active': True
                }
                user_payload.update(extracted_payload)

                if not record:
                    user_payload['is_verified'] = extracted_payload['is_verified'] = True
                    # start_time_create_user = time.time()
                    new_user_id = str(create_user(user_payload))
                    # print('user_payload: ', user_payload)
                    # execution_timer(start_time=start_time_create_user, message="MongoDB call create_user")

                    parsed_date = datetime.fromisoformat(str(timezone.now()))
                    date_of_join = parsed_date.strftime("%B %d, %Y")

                    user_profiles_payload = {
                        'user_id': ObjectId(new_user_id),
                        'username': None,
                        'first_name': extracted_payload.get('first_name'),
                        'last_name': extracted_payload.get('last_name'),
                        'full_name': extracted_payload.get('full_name'),
                        'gender': None,
                        'date_of_birth': None,
                        'birth_time': None,
                        'place_of_birth': {},
                        'current_location': extracted_payload.get('current_location', {}),
                        'mobile_number': extracted_payload.get("mobile_number", None),
                        'is_whatsapp_enabled': extracted_payload.get("is_whatsapp_enabled", False),
                        'country_code': extracted_payload.get("country_code", None),
                        'email': extracted_payload.get("email").lower() if extracted_payload.get("email") else None,
                        'default_language': default_language,
                        'default_astrology': extracted_payload.get("default_astrology", 'Vedic north'),
                        'date_of_join': date_of_join,
                        'is_primary_profile': True,
                        'is_previous_login': is_previous_login,
                        'is_active': True
                    }

                    # start_time_create_user_profile = time.time()
                    new_user_profile_id = str(
                        create_user_profile(user_profiles_payload))
                    # execution_timer(start_time=start_time_create_user_profile, message="MongoDB call create_user_profile")

                    clone_user_profile = user_profiles_payload.copy()

                    # start_time_get_token_and_secret_paths = time.time()
                    token_secret_path, user_cred_secret_path = vault_manager_object.get_token_and_secret_paths(
                        token_hash, user_email, False)
                    # execution_timer(start_time=start_time_get_token_and_secret_paths, message="Call vault get_token_and_secret_paths")

                    # start_time_delete_old_token = time.time()
                    vault_manager_object.delete_old_token(token_secret_path)
                    vault_manager_object.delete_old_token(
                        user_cred_secret_path)
                    # execution_timer(start_time=start_time_delete_old_token, message="Call vault start_time_delete_old_token")

                    extra_secret_data = extracted_payload.copy()

                    # start_time_save_token_to_vault = time.time()
                    success, token_hash, token_secret_path, expiry = vault_manager_object.save_token_to_vault(
                        user_id=new_user_id, **extra_secret_data)
                    # execution_timer(start_time=start_time_save_token_to_vault, message="Call vault save_token_to_vault")

                else:
                    new_user_id = str(record["_id"])

                target_cred = new_user_id
                jwt_type = "2f"
                token_expiry = get_expiry_timestamp(
                    expire_in_secs=Constants.AUTH_TOKEN_EXPIRY_IN_SECONDS)
                prepare_new_jwt_data = prepare_jwt_data_handler(
                    token_hash=token_hash,
                    token_secret_path=token_secret_path,
                    expiry=token_expiry,
                    jwt_type=jwt_type,
                    registration_required=False,
                    idx=target_cred
                )

                final_jwt_token = create_jwt_token(prepare_new_jwt_data)

                response = CookieService.create_session_cookie(
                    response=response, key="session-id", value=final_jwt_token, expiry=expiry)

                # Save device token to send notification
                if payload.get("user_device_token"):
                    user_type = payload.get("user_type", "customer")

                    # start_time_save_or_get_user_device_token = time.time()
                    # print('target_cred: ', target_cred)
                    save_or_get_user_device_token(payload.get("user_device_token"), target_cred, user_type, extracted_payload.get(
                        "platform_type"),  extracted_payload.get("device_type"))
                    # execution_timer(start_time=start_time_save_or_get_user_device_token, message="MongoDB call 2 times read/(create/update) save_or_get_user_device_token")

                required_to_sent_welcome_message = False if record and record.get(
                    'is_welcome_message_sent') else True

                user_id = str(record.get('_id')) if record else target_cred

                if required_to_sent_welcome_message and not extracted_payload.get("is_social_login") and extracted_payload.get('login_type') == 'email' and extracted_payload.get("email"):

                    if record:
                        recipient_email = record.get('email')
                        recipient_email = recipient_email.lower() if recipient_email else None
                    else:
                        recipient_email = extracted_payload.get("email")
                        recipient_email = recipient_email.lower() if recipient_email else None

                    # start_time_send_welcome_mail = time.time()
                    is_success, _ = send_welcome_mail(
                        recipient_email=recipient_email, language=default_language)
                    # execution_timer(start_time=start_time_send_welcome_mail, message="Call send_welcome_mail")

                    if is_success:
                        # start_time_update_user = time.time()
                        _ = update_user(user_id, payload={
                                        'is_welcome_message_sent': True})
                        # execution_timer(start_time=start_time_update_user, message="MongoDB call update_user")

            if message == 'OTP is expired':
                login_success, expiry, final_jwt_token = False, None, None

            response_data = {
                "id": target_cred,
                "otp_block_status": user_block_status,
                "otp_counter": otp_counter,
                "otp_max_tries": Constants.OTP_MAX_TRIES,
                'is_previous_login': is_previous_login
            }

            if login_success and success and final_jwt_token:
                if not record:
                    response_data['profile_id'] = new_user_profile_id
                else:
                    response_data['profile_id'] = str(user_profile.get('_id'))

                if '_id' in clone_user_profile:
                    clone_user_profile['profile_id'] = str(
                        clone_user_profile['_id'])
                    del clone_user_profile['_id']

                if 'user_id' in clone_user_profile:
                    clone_user_profile['user_id'] = str(
                        clone_user_profile['user_id'])

                response_data["auth_token"] = final_jwt_token
                response_data['expiry'] = token_expiry
                response_data["registration_required"] = False
                response_data.update(
                    **clone_user_profile
                )

                if not message:
                    message = language_config.get('login_successful_message')

                # # start_time_whitelisted_tokens = time.time()
                # whitelisted_tokens_collection = MongoDBCollections.WHITELISTED_TOKENS_COLLECTION
                # mongodb_service_manager_object = MongoDBServiceManager()

                # query = {
                #     "user_id": ObjectId(user_id),
                #     "token": str(final_jwt_token),
                #     "platform_type": extracted_payload.get("platform_type"),
                #     "device_type": extracted_payload.get("device_type"),
                # }

                # document = {
                #     "user_id": ObjectId(user_id),
                #     "token": str(final_jwt_token),
                #     "expiry": token_expiry,
                #     "platform_type": extracted_payload.get("platform_type"),
                #     "device_type": extracted_payload.get("device_type"),
                #     "created_at": datetime.now()
                # }

                # # pretty_print(document)

                # # # Create whitelisted tokens
                # # mongodb_service_manager_object.create_document(
                # #     collection_name=whitelisted_tokens_collection,
                # #     document=document
                # # )

                # mongodb_service_manager_object.update_document(
                #     collection_name=whitelisted_tokens_collection,
                #     query=query,
                #     update_data=document,
                #     upsert=True
                # )

                # execution_timer(start_time=start_time_whitelisted_tokens, message="MongoDB call create whitelisted_tokens")

                self.__cache_auth_token(
                    user_id=user_id,
                    final_jwt_token=final_jwt_token,
                    token_expiry=token_expiry,
                    platform_type=extracted_payload.get("platform_type"),
                    device_type=extracted_payload.get("device_type")
                )

                response = ApiResponse.success(
                    response=response, data=response_data, message=message)
            else:
                response_data["error"] = message
                message = language_config.get(
                    'otp_verification_failed_message')
                response = ApiResponse.auth_failed(
                    response=response, data=response_data, message=message)

            return response

        except Exception as exception:
            import traceback
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"
            print(f"==>> traceback_info: {traceback_info}")
            print(f"==>> exception_class: {exception_class}")
            print(f"==>> exception_info: {exception_info}")

            # return ApiResponse.internal_server_error(response=response, data={'error': 'Something went wrong.', 'exception': str(exception)}, traceback_info=traceback_info, exception_class=exception_class, exception_info=exception_info)
            raise exception

        finally:
            try:
                if mongodb_service_manager_object:
                    mongodb_service_manager_object.disconnect()
            except Exception:
                pass

    def __cache_auth_token(self, user_id, final_jwt_token, token_expiry, platform_type=None, device_type=None):
        try:
            key_db = KeyDBServiceManager(db_index=settings.AUTH_DB_INDEX)
            print(f"==>> key_db: {key_db}")

            # Generate a short key for quick token lookup
            short_key = generate_short_key(token=final_jwt_token)
            print(f"==>> short_key: {short_key}")

            current_time = int(time.time())  # Get current epoch time

            # Convert to TTL in seconds
            token_expiry_in_sec = round(token_expiry - current_time)

            token_data = {
                'id': str(user_id),
                'token': str(final_jwt_token),
                'created_at': round(datetime.now().timestamp()),
                'expiry': token_expiry_in_sec,
                'platform_type': platform_type,
                'device_type': device_type
            }
            print(f"==>> token_data: {token_data}")

            key_db.store_jwt_token(
                user_id, short_key, token_data, token_expiry_in_sec)

            return True
        except Exception as exception:
            print(f"==>> exception: {exception}")
            return False


class LogoutView(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = None

    @extend_schema(
        tags=["Authentication APIs"],
        description='Logout the user from the system',
        summary="Logout the user from the system",
    )
    def post(self, request):
        try:
            response = Response()

            user_id = request.user.get('id', None)

            if not ValidationHelper.validate_object_id(object_id=user_id):
                return ApiResponse.auth_failed(response, data={"error": Constants.PERMISSION_DENIED_ERROR})

            token = extract_token(request)

            # Generate short_key from token
            short_key = generate_short_key(token)

            # Create KeyDB service manager
            keydb_service_manager = KeyDBServiceManager(
                db_index=settings.AUTH_DB_INDEX)

            # Construct the key for KeyDB
            auth_key = f"auth_token_lookup:{short_key}:{user_id}"

            # Fetch token from KeyDB
            token_result_str = keydb_service_manager.get_jwt_token_data(user_id, short_key)
            token_result = json.loads(token_result_str) if isinstance(token_result_str, str) else token_result_str

            token_ttl = keydb_service_manager.client.ttl(auth_key)
            
            # Use default expiry if token not found or expired
            if token_ttl <= 0:
                token_ttl = Constants.AUTH_TOKEN_EXPIRY_IN_SECONDS
                
            # Delete the token from KeyDB
            keydb_service_manager.delete(auth_key)

            # Store token data in blacklist
            blacklist_data = {
                **token_result,
                'blacklisted_at': round(datetime.now().timestamp())
            }
            
            # Blacklist the token instead of deleting it
            blacklist_result = keydb_service_manager.blacklist_token(
                user_id=user_id,
                short_key=short_key,
                token_data=blacklist_data,
                expiry=token_ttl
            )
            
            if blacklist_result:
                logging.info(
                    f"Successfully blacklisted token for user: {user_id}")
            else:
                logging.warning(
                    f"Failed to blacklist token for user: {user_id}")

            response_data = {
                "message": "Logged out successfully"
            }

            return ApiResponse.success(response=response, data=response_data)

        except Exception as exception:
            get_traceback_str(exception)
            raise exception


class UserProfileCreateRetrieveUpdateDeleteView(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.RequestUpdateUserProfileSerializer

    @extend_schema(
        tags=["User Profile"],
        description='Retrieve user profile information.',
        summary="Get User Profile",
        parameters=[
            serializers.UserLanguageInputSerializer,
            serializers.ProfileIdInputSerializer
        ],
        responses=serializers.ResponseUserProfileSerializer
    )
    def get(self, request, *arg, **kwargs):
        response = Response()

        user_id = request.user.get('id', None)
        profile_id = request.query_params.get('profile_id', None)

        # Validate input parameters.
        if not ValidationHelper.validate_object_id(object_id=user_id):
            return ApiResponse.auth_failed(
                response=response,
                data={
                    "error_code": "INVALID_USER_ID",
                    "error": "You do not have permission to perform this action.",
                    "user_id": user_id
                },
                debug_info={
                    "exception": "InvalidUserIDException",
                    "detail": "The provided user ID '{}' is invalid or unauthorized.".format(user_id)
                },
                message="Permission denied. Please check your credentials or contact support."
            )

        if not ValidationHelper.validate_object_id(object_id=profile_id):
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "INVALID_PROFILE_ID",
                    "error": "The profile you are trying to access is unavailable.",
                    "profile_id": profile_id
                },
                debug_info={
                    "exception": "InvalidProfileIDException",
                    "detail": "Profile ID '{}' is invalid or does not exist.".format(profile_id)
                },
                message="We couldn't find your profile. Please try again or contact support if the issue persists."
            )

        query = {
            "_id": ObjectId(profile_id),
            "user_id": ObjectId(user_id),
            'is_active': True
        }

        projection = {
            "_id": 0,
            "username": 1,
            "first_name": 1,
            "last_name": 1,
            "full_name": 1,
            "gender": 1,
            "date_of_birth": 1,
            "birth_time": 1,
            "place_of_birth": 1,
            "current_location": 1,
            'country_code': 1,
            "mobile_number": 1,
            "email": 1,
            "default_language": 1,
            "default_astrology": 1,
            "is_default": 1,
            "is_primary_profile": 1,
            'profile_image_url': 1,
            'panchang_preferred_location': 1,
            'planetary_positions_location': 1,
            'routine_tracks': 1
        }
        profile = fetch_user_profile(query=query, projection=projection)

        if not profile:
            return ApiResponse.not_found(
                response=response,
                data={
                    "error_code": "PROFILE_NOT_FOUND",
                    "error": "The user profile you are trying to access does not exist. Please check the profile ID and try again."
                },
                message="User profile not found. Please verify the profile ID and try again."
            )

        if not profile.get('panchang_preferred_location'):
            profile['panchang_preferred_location'] = profile.get(
                'current_location', {})

        if profile.get('planetary_positions_location'):
            profile['planetary_positions_location'] = profile.get(
                'place_of_birth', {})

        return ApiResponse.success(response=response, data=profile)

    @async_to_sync
    @extend_schema(
        tags=["User Profile"],
        description='Update user profile information.',
        summary="Update User Profile",
        parameters=[
            serializers.ProfileIdInputSerializer
        ],
        responses=serializers.ResponseUserProfileSerializer
    )
    async def patch(self, request):
        response = Response()

        user_id = request.query_params.get('X_user_id')
        if user_id is None:
            user_id = request.user.get('id')

        profile_id = request.query_params.get('profile_id')

        payload = request.data

        # Check if payload is empty
        if not payload:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "NO_UPDATE_DATA_PROVIDED",
                    "error": "No data provided for update."
                },
                message="No data available for updating the profile. Please provide necessary details."
            )

        # Validate input parameters.
        if not ValidationHelper.validate_object_id(object_id=user_id):
            return ApiResponse.auth_failed(
                response=response,
                data={
                    "error_code": "INVALID_USER_ID",
                    "error": "You do not have permission to perform this action.",
                    "user_id": user_id
                },
                debug_info={
                    "exception": "InvalidUserIDException",
                    "detail": "The provided user ID '{}' is invalid or unauthorized.".format(user_id)
                },
                message="Permission denied. Please check your credentials or contact support."
            )

        if not ValidationHelper.validate_object_id(object_id=profile_id):
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "INVALID_PROFILE_ID",
                    "error": "The profile you are trying to access is unavailable.",
                    "profile_id": profile_id
                },
                debug_info={
                    "exception": "InvalidProfileIDException",
                    "detail": "Profile ID '{}' is invalid or does not exist.".format(profile_id)
                },
                message="We couldn't find your profile. Please try again or contact support if the issue persists."
            )

        # Validate Date of Birth format
        if payload.get('date_of_birth', '') and not ValidationHelper.validate_date_string(date_string=payload.get('date_of_birth', '')):
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "INVALID_DATE_OF_BIRTH",
                    "error": "The Date of Birth format is invalid."
                },
                message="Invalid Date of Birth format. Please use the correct format (YYYY-MM-DD)."
            )

        # Validate Place of Birth
        if payload.get('place_of_birth', '') and not payload.get('place_of_birth', None):
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "INVALID_PLACE_OF_BIRTH",
                    "error": "Invalid place of birth details."
                },
                message="The place of birth details provided are invalid. Please provide valid details."
            )

        mongodb_service_manager_object = MongoDBServiceManager()
        user_profiles_collection = MongoDBCollections.USER_PROFILE_COLLECTION

        query = {
            "_id": ObjectId(profile_id),
            "user_id": ObjectId(user_id),
            'is_active': True
        }

        projection = {
            "_id": 0,
            "date_of_birth": 1,
            "is_previous_login": 1
        }
        user_profile = await fetch_user_profile_async(query=query, projection=projection)

        for key in ['email', 'mobile_number', 'is_primary_profile', 'profile_id', 'greeting_message']:
            if key in payload:
                payload.pop(key)

        if 'first_name' in payload and 'last_name' in payload:
            payload['first_name'] = payload['first_name'].title()
            payload['last_name'] = payload['last_name'].title()

            payload['full_name'] = payload['first_name'] + \
                ' ' + payload['last_name']
            payload['username'] = payload['first_name']

        if 'gender' in payload:
            payload['gender'] = payload['gender'].title()

        payload['is_previous_login'] = True

        if 'date_of_birth' in payload and 'birth_time' in payload and 'place_of_birth' in payload:

            date_of_birth = payload.get('date_of_birth')

            birth_time = payload.get('birth_time')

            day, month, year = extract_date_components(
                date_string=date_of_birth)

            hours, minutes = extract_hours_minutes_24_hour(
                time_string=birth_time)

            place_of_birth = payload.get('place_of_birth')

            if 'is_mannual_entry' in place_of_birth and place_of_birth.get('is_mannual_entry', False):

                # Convert the string to float
                latitude = float(place_of_birth.pop('latitude', ''))
                longitude = float(place_of_birth.pop('longitude', ''))

                location_result = self.fetch_geolocation(latitude, longitude)

                location_result.update({
                    'city_name': location_result.pop('city', None),
                    'state_name': location_result.pop('state', None),
                    'country_name': location_result.pop('country', None),
                    'latitude': latitude,
                    'longitude': longitude
                })

                payload['place_of_birth'].update(**location_result)

                # payload['place_of_birth'].update({
                #     'utc_offset': 5.5
                # })

            request_payload_data = {
                'day': day,
                'month': month,
                'year': year,
                'hour': hours,
                'min': minutes,
                'lat': place_of_birth.get('latitude'),
                'lon': place_of_birth.get('longitude'),
                # Should be made dynamic once confirmed
                'tzone': place_of_birth.get('utc_offset', 5.5),
            }

            # --- Start birth nakshatra number logic ---
            try:
                basic_panchang_response, success = get_basic_panchang(
                    data=request_payload_data)
            except Exception as shubham:
                print(f"==>> shubham: {shubham}")
                
            print(f"==>> basic_panchang_response: {basic_panchang_response}")
            print(f"==>> success: {success}")
            if success:

                configurations_collection = MongoDBCollections.CONFIGURATIONS_COLLECTION
                nakshatra_sequence_id = MongoDBCollections.NAKSHATRA_SEQUENCE_ID

                config_query = {
                    '_id': nakshatra_sequence_id
                }

                nakshatra_sequence = await mongodb_service_manager_object.read_document_async(collection_name=configurations_collection, query=config_query)

                if nakshatra_sequence:
                    basic_panchang = basic_panchang_response.json()
                    birth_nakshatra = basic_panchang.get('nakshatra')
                    birth_nakshatra_number = nakshatra_sequence.get(
                        birth_nakshatra)

                    payload['birth_nakshatra_number'] = birth_nakshatra_number

            # --- End birth nakshatra number logic ---

            default_language = payload.get('default_language', 'en')
            advanced_panchang, success = get_advanced_panchang(
                data=request_payload_data, default_language=default_language)

            if success and advanced_panchang:
                payload['birth_advance_panchang'] = advanced_panchang.json()

            if date_of_birth:
                zodiac_sign = get_zodiac_sign(dob=date_of_birth)
                payload['birth_zodiac_sign'] = zodiac_sign

        root_query = {
            'user_id': ObjectId(user_id),
            'is_primary_profile': True,
            'is_active': True
        }
        root_projection = {
            "_id": 0,
            "place_of_birth": 1,
            "current_location": 1,
            "first_name": 1
        }

        root_profile = await fetch_user_profile_async(query=root_query, projection=root_projection)

        if 'current_location' not in payload \
                or not payload.get('current_location', {}) \
                or 'latitude' not in payload.get('current_location', {}) \
                or 'longitude' not in payload.get('current_location', {}) \
                or 'utc_offset' not in payload.get('current_location', {}) \
                or 'offset' not in payload.get('current_location', {}):
            payload['current_location'] = root_profile.get(
                'current_location', {}) or payload.get('place_of_birth', {})

        # payload['current_location'] = payload['current_location'] if 'current_location' in payload and payload.get('current_location', {}) else payload.get('place_of_birth', {})

        # payload["is_active"] = True
        user_profile_result = await mongodb_service_manager_object.update_document_async(
            collection_name=user_profiles_collection,
            query=query,
            update_data=payload
        )

        if not user_profile_result:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "USER_PROFILE_UPDATE_FAILED",
                    "error": "We were unable to update your profile. Please provide valid details and try again."
                },
                message="Profile update failed. Please verify the details and try again."
            )

        query = {
            "_id": ObjectId(profile_id),
            "user_id": ObjectId(user_id),
            'is_active': True
        }
        projection = {
            "_id": 0,
            "username": 1,
            "first_name": 1,
            "last_name": 1,
            "full_name": 1,
            "gender": 1,
            "date_of_birth": 1,
            "birth_time": 1,
            "place_of_birth": 1,
            "current_location": 1,
            "mobile_number": 1,
            "email": 1,
            "default_language": 1,
            "default_astrology": 1,
            "is_primary_profile": 1,
            "is_default": 1,
            "profile_image_url": 1,
            "created_at": 1,
            "is_previous_login": 1,
            'panchang_preferred_location': 1,
            'planetary_positions_location': 1,
            'routine_tracks': 1
        }

        profile = await fetch_user_profile_async(query=query, projection=projection)

        profile = profile.copy()
        for key in ['user_id', 'birth_advance_panchang', 'birth_nakshatra_number', 'birth_zodiac_sign', 'updated_at', 'date_of_join', 'is_active']:
            if key in profile:
                profile.pop(key, None)

        # Update profile related informations for user to show
        token = extract_token(request=request)

        # with ThreadPoolExecutor(max_workers=2) as executor:
        #     print("Calling background tasks")
        #     executor.submit(update_user_profile_related_information, **{
        #         'user_id': user_id,
        #         'profile_id': profile_id,
        #         'token': token
        #     })
        # thread = threading.Thread(target=update_user_profile_related_information, args=(user_id, profile_id, token,))
        # thread.start()

        # thread = threading.Thread(target=update_user_profile_related_information_thread, args=(user_id, profile_id, token,))
        # thread.start()

        is_previous_login = user_profile.get('is_previous_login', False)
        # await update_user_profile_related_information_async(user_id=user_id, profile_id=profile_id, token=token, is_previous_login=is_previous_login)

        update_insights_related_information = UpdateInsightsRelatedInformationAsync()
        await update_insights_related_information.update_user_profile_related_information_async(user_id=user_id, profile_id=profile_id, token=token, is_previous_login=is_previous_login)

        # update_user_profile_related_information_thread(user_id=user_id, profile_id=profile_id, token=token)

        # Run the async function
        # asyncio.run(update_user_profile_related_information(user_id=user_id, profile_id=profile_id, token=token))

        print("Profile updated successfully")
        return ApiResponse.success(response=response, data=profile, message="Profile updated successfully")

    def fetch_geolocation(self, lat, lng):
        geolocation_service = GeolocationServiceManager()
        location_timezone_data = geolocation_service.get_timezone(lat, lng)
        location_data = geolocation_service.get_location_from_coordinates(
            lat, lng)

        return {**location_timezone_data, **location_data}

    @async_to_sync
    @extend_schema(
        tags=["User Profile"],
        description='Add user profile information.',
        summary="Create User Profile",
        responses=serializers.ResponseUserProfileSerializer
    )
    async def post(self, request):
        response = Response()
        # Assuming user ID is stored in the request object
        user_id = request.user.get('id')

        payload = request.data.copy()

        # Validate input parameters.
        if not ValidationHelper.validate_object_id(object_id=user_id):
            return ApiResponse.auth_failed(
                response=response,
                data={
                    "error_code": "INVALID_USER_ID",
                    "error": "You do not have permission to perform this action.",
                    "user_id": user_id
                },
                debug_info={
                    "exception": "InvalidUserIDException",
                    "detail": "The provided user ID '{}' is invalid or unauthorized.".format(user_id)
                },
                message="Permission denied. Please check your credentials or contact support."
            )

        required_fields = self.fetch_required_fields(payload)

        missing_fields = ValidationHelper.validate_required_fields(
            payload, required_fields)

        if missing_fields:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "MISSING_REQUIRED_FIELDS",
                    "error": "One or more required fields are missing. Missing fields: {}".format(", ".join(missing_fields)),
                    "missing_fields": missing_fields  # List of fields that are missing
                },
                debug_info={
                    "exception": "MissingFieldsException",
                    "detail": "The following required fields are missing: {}".format(", ".join(missing_fields))
                },
                message="Please provide all required fields and try again."
            )

        # Logic for validating user number of profiles created
        user_profiles_collection = MongoDBCollections.USER_PROFILE_COLLECTION
        mongodb_service_manager_object = MongoDBServiceManager()

        query = {
            'user_id': ObjectId(user_id),
            # 'is_primary_profile': False,
            'is_active': True
        }

        projection = {
            '_id': 0,
            'current_location': 1,
            'place_of_birth': 1,
            'is_primary_profile': 1,
            "is_premium": 1
        }

        user_profiles = await mongodb_service_manager_object.list_documents_async(collection_name=user_profiles_collection, filters=query, projection=projection)

        # find a primary profile from user profiles
        primary_profile = [prof for prof in user_profiles if prof.get('is_primary_profile', True)]
        
        primary_profile = primary_profile[0] if len(primary_profile) > 0 else {}
        
        max_profile_allowed = self._get_max_profiles_allowed(primary_profile)
                
        if len(user_profiles) > 1:
            if len(user_profiles) - 1 >= max_profile_allowed: # Constants.USER_SUB_PROFILES_MAX_LIMIT:
                return ApiResponse.error(
                    response=response,
                    data={
                        "error_code": "MAX_USER_SUB_PROFILES_REACHED",
                        "error": "You have reached the maximum number of user profiles allowed. Please delete or deactivate some profiles to create a new one."
                    },
                    message="Maximum number of user profiles reached. Please delete or deactivate some profiles to create a new one."
                )

        root_profile_list = [prof for prof in user_profiles if prof.get(
            'is_primary_profile', True)]
        root_profile = root_profile_list[0] if len(
            root_profile_list) > 0 else {}

        # Validate and sanitize date of birth
        parsed_date = datetime.fromisoformat(str(timezone.now()))
        date_of_join = parsed_date.strftime("%B %d, %Y")

        updated_document = {
            'user_id': ObjectId(user_id)
        }

        if 'first_name' in payload and 'last_name' in payload:
            payload['first_name'] = payload['first_name'].title()
            payload['last_name'] = payload['last_name'].title()

            payload['full_name'] = payload['first_name'] + \
                ' ' + payload['last_name']
            payload['username'] = payload['first_name']

        payload['gender'] = payload['gender'].title()

        if 'date_of_birth' in payload and 'birth_time' in payload and 'place_of_birth' in payload:

            date_of_birth = payload.get('date_of_birth')
            # pretty_print(date_of_birth)

            birth_time = payload.get('birth_time')
            # pretty_print(birth_time)

            day, month, year = extract_date_components(
                date_string=date_of_birth)
            # pretty_print(day, month, year)

            hours, minutes = extract_hours_minutes_24_hour(
                time_string=birth_time)
            # pretty_print(hours, minutes)

            place_of_birth = payload.get('place_of_birth')

            if 'is_mannual_entry' in place_of_birth and place_of_birth.get('is_mannual_entry', False):

                # Convert the string to float
                latitude = float(place_of_birth.pop('latitude', ''))
                longitude = float(place_of_birth.pop('longitude', ''))

                location_result = self.fetch_geolocation(latitude, longitude)

                location_result.update({
                    'city_name': location_result.pop('city', None),
                    'state_name': location_result.pop('state', None),
                    'country_name': location_result.pop('country', None),
                    'latitude': latitude,
                    'longitude': longitude
                })

                payload['place_of_birth'].update(**location_result)

                # payload['place_of_birth'].update({
                #     'utc_offset': 5.5
                # })

            request_payload_data = {
                'day': day,
                'month': month,
                'year': year,
                'hour': hours,
                'min': minutes,
                'lat': place_of_birth.get('latitude'),
                'lon': place_of_birth.get('longitude'),
                # Should be made dynamic once confirmed
                'tzone': place_of_birth.get('utc_offset', 5.5),
            }

            # --- Start birth nakshatra number logic ---

            basic_panchang_response, success = get_basic_panchang(
                data=request_payload_data)

            print(f"==>> basic_panchang_response: {basic_panchang_response}")
            print(f"==>> success: {success}")
            if success:

                configurations_collection = MongoDBCollections.CONFIGURATIONS_COLLECTION
                nakshatra_sequence_id = MongoDBCollections.NAKSHATRA_SEQUENCE_ID

                config_query = {
                    '_id': nakshatra_sequence_id
                }

                nakshatra_sequence = await mongodb_service_manager_object.read_document_async(collection_name=configurations_collection, query=config_query)

                if nakshatra_sequence:
                    basic_panchang = basic_panchang_response.json()
                    birth_nakshatra = basic_panchang.get('nakshatra')
                    birth_nakshatra_number = nakshatra_sequence.get(
                        birth_nakshatra)

                    payload['birth_nakshatra_number'] = birth_nakshatra_number

            # --- End birth nakshatra number logic ---

            default_language = payload.get('default_language', 'en')
            advanced_panchang, success = get_advanced_panchang(
                data=request_payload_data, default_language=default_language)

            if success and advanced_panchang:
                payload['birth_advance_panchang'] = advanced_panchang.json()

            if date_of_birth:
                zodiac_sign = get_zodiac_sign(dob=date_of_birth)
                payload['birth_zodiac_sign'] = zodiac_sign

        # geoip_service_manager_object = GeoIPServiceManager()

        # ip_address = geoip_service_manager_object.get_client_ip(request)

        # success, geolocation = geoip_service_manager_object.get_location(ip_address)

        # True {'country': 'India', 'country_code': 'IN', 'region': 'Karnataka', 'city': 'Bengaluru', 'latitude': 12.9634, 'longitude': 77.5855, 'postal_code': '560008'}

        # if success and geolocation:
        #     payload['current_location'] = geolocation
        #     # country_name = geolocation.get("country", None)

        # payload['ip_address'] = ip_address

        if 'current_location' not in payload \
                or not payload.get('current_location', {}) \
                or 'latitude' not in payload.get('current_location', {}) \
                or 'longitude' not in payload.get('current_location', {}) \
                or 'utc_offset' not in payload.get('current_location', {}) \
                or 'offset' not in payload.get('current_location', {}):
            payload['current_location'] = root_profile.get(
                'current_location', {}) or payload.get('place_of_birth', {})

        if not payload.get('panchang_preferred_location', {}):
            payload['panchang_preferred_location'] = root_profile.get(
                'current_location', {})

        updated_document.update({
            **payload,
            'date_of_join': date_of_join,
            'is_primary_profile': False,
            'is_default': False,
            'is_active': True,
        })

        user_profile_collection = MongoDBCollections.USER_PROFILE_COLLECTION
        profile_created = await mongodb_service_manager_object.create_document_async(collection_name=user_profile_collection, document=updated_document)

        if not profile_created:
            return ApiResponse.not_found(
                response=response,
                data={
                    "error_code": "USER_PROFILE_CREATION_FAILED",
                    "error": "We were unable to create your profile. Ensure all required fields are correctly filled and try again."
                },
                message="Profile creation unsuccessful. Please verify your details and try again."
            )

        if '_id' in updated_document:
            updated_document["profile_id"] = str(
                updated_document.pop("_id", None))

        for key in ['user_id', 'birth_advance_panchang', 'birth_nakshatra_number', 'birth_zodiac_sign', 'updated_at', 'date_of_join', 'is_active']:
            if key in updated_document:
                updated_document.pop(key, None)

        # Update profile related informations for user to show
        token = extract_token(request=request)

        # with ThreadPoolExecutor(max_workers=2) as executor:
        #     print("Calling background tasks")
        #     executor.submit(update_user_profile_related_information, **{
        #         'user_id': user_id,
        #         'profile_id': profile_id,
        #         'token': token
        #     })
        update_insight_related_information_thread = UpdateInsightRelatedInformationThread()
        thread = threading.Thread(target=update_insight_related_information_thread.update_user_profile_related_information, args=(
            user_id, updated_document.get("profile_id"), token,))
        thread.start()

        # await update_user_profile_related_information_async(user_id=user_id, profile_id=updated_document.get("profile_id"), token=token)

        # update_user_profile_related_information(user_id=user_id, profile_id=updated_document.get("profile_id"), token=token)

        return ApiResponse.success(response=response, data=updated_document, message="Profile added successfully")

    def _get_max_profiles_allowed(self, primary_profile):
        """
        Get the maximum number of profiles allowed based on subscription plan.
        
        Args:
            primary_profile (dict): The primary profile containing subscription info
            
        Returns:
            int: Maximum number of profiles allowed (defaults to 1)
        """
        configurations = get_configurations()
        subscription_master = configurations.get('subscription_master', {})
        plans = subscription_master.get('plans', {})
        max_profile_allowed = 1  # Default value
        
        # Find the appropriate plan based on premium status
        plan_id = 'astrosure_premium_subscriptions' if primary_profile.get("is_premium", False) else 'basic'
        
        # Get the matching plan
        matching_plan = next((plan for plan in plans if plan.get('plan_id') == plan_id), None)
        
        if matching_plan:
            max_profile_allowed = matching_plan.get("features", {}).get('sub_profile_addition', {}).get("max_allowed", 1)
            
        return max_profile_allowed
    
    @extend_schema(
        tags=["User Profile"],
        description='Delete user profile information.',
        summary="Delete User Profile",
        parameters=[
            serializers.ProfileIdInputSerializer
        ]
    )
    def delete(self, request):
        response = Response()

        user_id = request.user.get('id')
        profile_id = request.query_params.get('profile_id')

        # Validate input parameters.
        if not ValidationHelper.validate_object_id(object_id=user_id):
            return ApiResponse.auth_failed(
                response=response,
                data={
                    "error_code": "INVALID_USER_ID",
                    "error": "You do not have permission to perform this action.",
                    "user_id": user_id
                },
                debug_info={
                    "exception": "InvalidUserIDException",
                    "detail": "The provided user ID '{}' is invalid or unauthorized.".format(user_id)
                },
                message="Permission denied. Please check your credentials or contact support."
            )

        if not ValidationHelper.validate_object_id(object_id=profile_id):
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "INVALID_PROFILE_ID",
                    "error": "The profile you are trying to access is unavailable.",
                    "profile_id": profile_id
                },
                debug_info={
                    "exception": "InvalidProfileIDException",
                    "detail": "Profile ID '{}' is invalid or does not exist.".format(profile_id)
                },
                message="We couldn't find your profile. Please try again or contact support if the issue persists."
            )

        query = {
            "_id": ObjectId(profile_id),
            "user_id": ObjectId(user_id),
            'is_primary_profile': False,
            'is_active': True
        }

        mongodb_service_manager_object = MongoDBServiceManager()
        user_profiles_collection = MongoDBCollections.USER_PROFILE_COLLECTION

        delete_result = mongodb_service_manager_object.delete_document(
            collection_name=user_profiles_collection, query=query)

        if not delete_result:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "USER_PROFILE_NOT_FOUND",
                    "error": "User profile not found or has already been deleted."
                },
                message="The user profile you are trying to delete was not found or has already been deleted."
            )

        return ApiResponse.success(response=response, data={"message": "User profile has been deleted successfully."}, message="User profile deleted successfully.")

    def fetch_required_fields(self, payload):
        # Determine required fields based on is_social_login and login_type
        required_fields = [
            "first_name", "last_name", "gender", "date_of_birth", "birth_time", "place_of_birth"
        ]

        return required_fields


class ListUserProfilesView(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.RequestUpdateUserProfileSerializer

    @extend_schema(
        tags=["User Profile"],
        description='List user profile information.',
        summary="List User Profile",
    )
    def get(self, request):
        try:
            response = Response()
            # Assuming user ID is stored in the request object
            user_id = request.user.get('id')

            # Validate input parameters.
            if not ValidationHelper.validate_object_id(object_id=user_id):
                return ApiResponse.auth_failed(
                    response=response,
                    data={
                        "error_code": "INVALID_USER_ID",
                        "error": "You do not have permission to perform this action.",
                        "user_id": user_id
                    },
                    debug_info={
                        "exception": "InvalidUserIDException",
                        "detail": "The provided user ID '{}' is invalid or unauthorized.".format(user_id)
                    },
                    message="Permission denied. Please check your credentials or contact support."
                )
            start_time = time.time()

            user_profile_collection = MongoDBCollections.USER_PROFILE_COLLECTION

            projection = {
                "username": 1,
                "first_name": 1,
                "last_name": 1,
                "full_name": 1,
                "gender": 1,
                "date_of_birth": 1,
                "birth_time": 1,
                "place_of_birth": 1,
                "current_location": 1,
                'country_code': 1,
                "mobile_number": 1,
                "email": 1,
                "default_language": 1,
                "default_astrology": 1,
                "is_default": 1,
                "is_primary_profile": 1,
                "profile_image_url": 1,
                "panchang_preferred_location": 1,
                "planetary_positions_location": 1,
                "is_premium": 1,
                "birth_moon_sign": 1,
                "birth_ascendant_sign": 1,
                "relationship":1
            }
            query = {
                "user_id": ObjectId(user_id),
                'is_active': True
            }

            mongodb_service_manager_object = MongoDBServiceManager()
            user_profiles = mongodb_service_manager_object.list_documents(
                collection_name=user_profile_collection,
                filters=query,
                projection=projection,
                order_by='created_at',
                order_type='ASC'
            )
            execution_timer(
                start_time=start_time, message="MongoDBServiceManager list_documents mongodb")

            profiles = []
            start_time = time.time()
            for profile in user_profiles:
                profile['profile_id'] = str(profile.pop('_id'))

                if not profile.get('panchang_preferred_location'):
                    profile['panchang_preferred_location'] = profile.get(
                        'current_location', {})

                if not profile.get('planetary_positions_location'):
                    profile['planetary_positions_location'] = profile.get(
                        'place_of_birth', {})

                profiles.append(profile['profile_id'])

            execution_timer(start_time=start_time,
                            message="ListUserProfilesView For Loop")

            # language_config = get_configurations()

            # find a primary profile from user profiles
            primary_profile = [prof for prof in user_profiles if prof.get('is_primary_profile', True)]
            
            primary_profile = primary_profile[0] if len(primary_profile) > 0 else {}

            # ---- NEW LOGIC: Add has_<relationship> flags ----
            if primary_profile:
                relationships = set()
                for prof in user_profiles:
                    rel = prof.get("relationship")
                    if rel and isinstance(rel, str):
                        rel = rel.strip().lower()
                        if rel:
                            relationships.add(rel)

                for rel in relationships:
                    primary_profile[f"has_{rel}"] = True
            
            max_profile_allowed = self._get_max_profiles_allowed(primary_profile)
        
            notifications_collection = MongoDBCollections.NOTIFICATIONS_COLLECTION
            query = {
                'profile_id': {'$in': profiles},
                "read": False
            }

            unread_notifications_count = mongodb_service_manager_object.count_documents(
                collection_name=notifications_collection, query=query)

            data_set = {
                "max_profile_count": max_profile_allowed,
                "unread_notifications_count": unread_notifications_count if unread_notifications_count else 0,
                "members": user_profiles
            }

            return ApiResponse.success(response=response, data=data_set)

        except Exception as exception:
            import traceback
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"

            return ApiResponse.internal_server_error(response=response, data={'error': 'Something went wrong.', 'exception': str(exception)}, traceback_info=traceback_info, exception_class=exception_class, exception_info=exception_info)
        finally:
            try:
                if mongodb_service_manager_object:
                    mongodb_service_manager_object.disconnect()
            except Exception:
                pass

    def _get_max_profiles_allowed(self, primary_profile):
        """
        Get the maximum number of profiles allowed based on subscription plan.
        
        Args:
            primary_profile (dict): The primary profile containing subscription info
            
        Returns:
            int: Maximum number of profiles allowed (defaults to 1)
        """
        configurations = get_configurations()
        subscription_master = configurations.get('subscription_master', {})
        plans = subscription_master.get('plans', {})
        max_profile_allowed = 1  # Default value
        
        # Find the appropriate plan based on premium status
        plan_id = 'astrosure_premium_subscriptions' if primary_profile.get("is_premium", False) else 'basic'
        
        # Get the matching plan
        matching_plan = next((plan for plan in plans if plan.get('plan_id') == plan_id), None)
        
        if matching_plan:
            max_profile_allowed = matching_plan.get("features", {}).get('sub_profile_addition', {}).get("max_allowed", 1)
            
        return max_profile_allowed

class SetDefaultProfileView(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.ProfileIdInputSerializer

    @extend_schema(
        tags=["User Profile"],
        description='Set a user profile as default. Only one profile can be default at a time.',
        summary="Set Default User Profile",
    )
    def post(self, request):
        response = Response()
        # Assuming user ID is stored in the request object
        user_id = request.user.get('id')

        # Validate input parameters.
        if not ValidationHelper.validate_object_id(object_id=user_id):
            return ApiResponse.auth_failed(
                response=response,
                data={
                    "error_code": "INVALID_USER_ID",
                    "error": "You do not have permission to perform this action.",
                    "user_id": user_id
                },
                debug_info={
                    "exception": "InvalidUserIDException",
                    "detail": "The provided user ID '{}' is invalid or unauthorized.".format(user_id)
                },
                message="Permission denied. Please check your credentials or contact support."
            )

        # Get profile ID to set as default
        profile_id = request.data.get('profile_id')
        if not ValidationHelper.validate_object_id(object_id=profile_id):
            return ApiResponse.validation_failed(
                response=response,
                data={
                    "error_code": "INVALID_PROFILE_ID",
                    "error": "The provided profile ID is invalid.",
                    "profile_id": profile_id
                },
                message="Invalid profile ID provided."
            )

        start_time = time.time()
        user_profile_collection = MongoDBCollections.USER_PROFILE_COLLECTION

        bulk_operations = [
            UpdateMany(
                filter={"user_id": ObjectId(user_id)},
                update={"$set": {"is_default": False}}
            ),
            UpdateOne(
                filter={"_id": ObjectId(profile_id),
                        "user_id": ObjectId(user_id)},
                update={"$set": {"is_default": True}}
            )
        ]

        # Perform bulk write operations
        mongodb_service_manager_object = MongoDBServiceManager()
        result = mongodb_service_manager_object.bulk_write(
            collection_name=user_profile_collection,
            operations=bulk_operations
        )

        if result.modified_count <= 0:
            return ApiResponse.validation_failed(
                response=response,
                data={
                    "error_code": "NO_DEFAULT_PROFILE_FOUND",
                    "error": "No default profile found for the user."
                },
                message="No default profile found for the user."
            )

        execution_timer(start_time=start_time,
                        message="MongoDBServiceManager bulk_write")

        return ApiResponse.success(response=response, data={"message": "Profile set as default successfully."}, message="The profile has been successfully set as the default.")


class EmailUpdateView(APIView):
    """
    View to handle email update requests for user profiles.

    Attributes:
        authentication_classes: Specifies the authentication class to be used.
        permission_classes: Specifies the permission class to be used.
        serializer_class: Specifies the serializer class for validating input data.
    """
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.EmailUpdateSerializer

    @extend_schema(
        tags=["Email Authentication APIs"],
        description='Endpoint to initiate the process of updating a user\'s email address. Sends a verification OTP to the new email address.',
        summary='Initiate Email Update',
        # parameters=[serializers.ProfileIdInputSerializer]
    )
    def post(self, request, *args, **kwargs):
        """
        Handle POST request to initiate email update.

        Args:
            request: The HTTP request object containing user data.
            profile_id: The ID of the user profile to be updated.

        Returns:
            Response object with status and message.
        """
        response = Response()

        user_id = request.user.get('id', None)
        # profile_id = request.query_params.get('profile_id', None)

        # Validate input parameters.
        if not ValidationHelper.validate_object_id(object_id=user_id):
            return ApiResponse.auth_failed(
                response=response,
                data={
                    "error_code": "INVALID_USER_ID",
                    "error": "You do not have permission to perform this action.",
                    "user_id": user_id
                },
                debug_info={
                    "exception": "InvalidUserIDException",
                    "detail": "The provided user ID '{}' is invalid or unauthorized.".format(user_id)
                },
                message="Permission denied. Please check your credentials or contact support."
            )

        # if not ValidationHelper.validate_object_id(object_id=profile_id):
        #     return ApiResponse.error(
        #         response=response,
        #         data={
        #             "error_code": "INVALID_PROFILE_ID",
        #             "error": "The profile you are trying to access is unavailable.",
        #             "profile_id": profile_id
        #         },
        #         debug_info={
        #             "exception": "InvalidProfileIDException",
        #             "detail": "Profile ID '{}' is invalid or does not exist.".format(profile_id)
        #         },
        #         message="We couldn't find your profile. Please try again or contact support if the issue persists."
        #     )

        user_email = request.data.get('email', None)
        user_email = user_email.lower() if user_email else None
        projection = {"default_language": 1, "email": 1}
        query = {
            # '_id': ObjectId(profile_id),
            'user_id': ObjectId(user_id),
            'is_primary_profile': True,
            'is_active': True,
        }
        user_profile = fetch_user_profile(query=query, projection=projection)
        default_language = user_profile.get("default_language")
        language_config = get_language_config(language=default_language)

        if not user_email:
            return ApiResponse.error(response=response, data={"error": "Email address is required"}, message="Email address is required")

        if not ValidationHelper.validate_email(email=user_email):
            return ApiResponse.error(response=response, data={"error": f"Invalid email address: {user_email}"}, message="Invalid email address")

        token = extract_token(request=request)
        extracted_payload = extract_jwt_payload(token=token)

        token_hash = extracted_payload.get('token_key')
        
        admin_flag = extracted_payload.get("user_type") == "admin"

        vault_manager_object = VaultServiceManager()
        _, _, _, _, _, user_blocked, remaining_hour, remaining_minutes = vault_manager_object.validate_user(request_type_login=True, user_id=user_id, raw_password=None, admin=admin_flag)
        
        if user_blocked and (remaining_hour > 0 or remaining_minutes > 0):

            if remaining_hour == 0 and remaining_minutes > 0:
                blocked_error_message = language_config.get(
                    'otp_block_error_minute_message').format(remaining_minutes)
            else:
                blocked_error_message = language_config.get(
                    'otp_block_error_message').format(remaining_hour, remaining_minutes)

            response_data = {
                'otp_block_status': user_blocked,
                'error': blocked_error_message
            }

            response = ApiResponse.user_blocked(
                response=response, data=response_data, message=language_config.get('user_blocked_message'))
            
            return response
        

        if not user_profile:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "PROFILE_NOT_FOUND",
                    "error": "Profile not found."
                },
                message="Profile not found."
            )

        if "email" in user_profile and user_profile.get("email"):
            if user_email == user_profile.get('email').lower():
                return ApiResponse.error(
                    response=response,
                    data={
                        "error_code": "EMAIL_ALREADY_EXISTS",
                        "error": "The email address you provided is already associated with your account.",
                        "email": user_email
                    },
                    message="The email address already exists with your account. Please provide a different email address."
                )

        projection = {"user_id": 1, "mobile_number": 1}
        query = {
            'user_id': {'$ne': ObjectId(user_id)},  # user_id should not match
            'is_primary_profile': True,
            'is_active': True,
            'email': user_email
        }

        users_with_same_profile = fetch_user_profile(
            query=query, projection=projection)

        if users_with_same_profile:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "EMAIL_ALREADY_EXISTS",
                    "error": "The email address you provided is already associated with another account.",
                    "email": user_email
                },
                message="The email address already exists in the system. Please provide a different email address."
            )

        verification_status = send_verification_otp_mail(
            recipient_email=user_email, token_hash=token_hash, language=default_language)

        if not verification_status:
            return ApiResponse.error(response=response, data={"error": "Failed to send verification email."}, message="Failed to send verification email")

        input_dict = {'email': user_email, 'iat': int(
            datetime.now().timestamp()), 'expiry': get_expiry_timestamp(expire_in_mins=10)}
        otp_token = dict_to_base64(input_dict=input_dict)

        message = language_config.get(
            'verification_mail_sent_successfully_message')

        return ApiResponse.success(response=response, data={'otp_token': otp_token}, message=message)


class VerifyEmailOTPView(APIView):
    """
    View to handle the verification of OTP for email updates.

    Attributes:
        authentication_classes: Specifies the authentication class to be used.
        permission_classes: Specifies the permission class to be used.
        serializer_class: Specifies the serializer class for validating input data.
    """
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.VerifyEmailOTPSerializer

    @extend_schema(
        tags=["Email Authentication APIs"],
        description='Endpoint to verify the OTP sent to the user\'s email address for updating the email.',
        summary="Verify Email OTP",
        # parameters=[serializers.ProfileIdInputSerializer]
    )
    def post(self, request, *args, **kwargs):
        """
        Handle POST request to verify email update OTP.

        Args:
            request: The HTTP request object containing user data.
            profile_id: The ID of the user profile to be updated.

        Returns:
            Response object with status and message.
        """
        response = Response()

        # error_msg = 'Invalid OTP'
        user_input = request.data

        user_id = request.user.get('id')
        # profile_id = request.query_params.get('profile_id', None)

        # Validate input parameters.
        if not ValidationHelper.validate_object_id(object_id=user_id):
            return ApiResponse.auth_failed(
                response=response,
                data={
                    "error_code": "INVALID_USER_ID",
                    "error": "You do not have permission to perform this action.",
                    "user_id": user_id
                },
                debug_info={
                    "exception": "InvalidUserIDException",
                    "detail": "The provided user ID '{}' is invalid or unauthorized.".format(user_id)
                },
                message="Permission denied. Please check your credentials or contact support."
            )

        # if not ValidationHelper.validate_object_id(object_id=profile_id):
        #     return ApiResponse.error(
        #         response=response,
        #         data={
        #             "error_code": "INVALID_PROFILE_ID",
        #             "error": "The profile you are trying to access is unavailable.",
        #             "profile_id": profile_id
        #         },
        #         debug_info={
        #             "exception": "InvalidProfileIDException",
        #             "detail": "Profile ID '{}' is invalid or does not exist.".format(profile_id)
        #         },
        #         message="We couldn't find your profile. Please try again or contact support if the issue persists."
        #     )

        missing_required_fields = ValidationHelper.validate_required_fields(
            user_input=user_input, required_fields=['otp', 'otp_token'])

        if missing_required_fields:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "MISSING_REQUIRED_FIELDS",
                    "error": "One or more required fields are missing. Missing fields: {}".format(", ".join(missing_required_fields)),
                    "missing_fields": missing_required_fields
                },
                debug_info={
                    "exception": "MissingRequiredFieldsException",
                    "detail": "The following required fields are missing: {}".format(", ".join(missing_required_fields))
                },
                message="Some required fields are missing. Please provide all required information."
            )

        email_otp = request.data.get('otp', None)
        otp_token = request.data.get('otp_token', None)

        if not email_otp or not otp_token:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "MISSING_OTP_DETAILS",
                    "error": "Both email OTP and OTP token are required.",
                    "details": {
                        "email_otp_present": bool(email_otp),
                        "otp_token_present": bool(otp_token)
                    }
                },
                message="Both email OTP and OTP token are required. Please provide both to proceed."
            )

        user_data = base64_to_dict(base64_str=otp_token)

        expiry = user_data.get('expiry', None)
        iat = user_data.get('iat', None)

        # Check if OTP is expired
        if not expiry or (int(round(timezone.now().timestamp())) > expiry and (int(round(timezone.now().timestamp())) - iat) > 300):
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "OTP_EXPIRED",
                    "error": "The OTP has expired. Please request a new OTP.",
                    "expiry_timestamp": expiry,
                    "current_timestamp": int(round(timezone.now().timestamp()))
                },
                debug_info={
                    "exception": "OtpExpiredException",
                    "detail": "OTP expired check failed. Expiry timestamp: {}, Current timestamp: {}, Issued at: {}".format(expiry, int(round(timezone.now().timestamp())), iat)
                },
                message="The OTP you entered has expired. Please request a new OTP and try again."
            )

        email = user_data.get('email', None)
        email = email.lower() if email else None

        if not ValidationHelper.validate_email(email=email):
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "INVALID_EMAIL",
                    "error": f"The provided email address '{email}' is not valid.",
                    "email": email
                },
                message="The email address you entered is invalid. Please provide a valid email address."
            )

        token = extract_token(request=request)
        extracted_payload = extract_jwt_payload(token=token)

        token_hash = extracted_payload.get('token_key')

        projection = {"default_language": 1, "email": 1}
        query = {
            # '_id': ObjectId(profile_id),
            'user_id': ObjectId(user_id),
            'is_primary_profile': True,
            'is_active': True,
        }

        user_profile = fetch_user_profile(query=query, projection=projection)

        if not user_profile:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "PROFILE_NOT_FOUND",
                    "error": "Profile not found."
                },
                message="Profile not found."
            )

        if "email" in user_profile and user_profile.get("email"):
            if email == user_profile.get('email'):
                return ApiResponse.error(
                    response=response,
                    data={
                        "error_code": "EMAIL_ALREADY_EXISTS",
                        "error": "The email address you provided is already associated with your account.",
                        "email": email
                    },
                    message="The email address already exists with your account. Please provide a different email address."
                )

        projection = {"user_id": 1, "mobile_number": 1}
        query = {
            'user_id': {'$ne': ObjectId(user_id)},  # user_id should not match
            'is_primary_profile': True,
            'is_active': True,
            'email': email
        }

        users_with_same_profile = fetch_user_profile(
            query=query, projection=projection)

        if users_with_same_profile:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "EMAIL_ALREADY_EXISTS",
                    "error": "The email address you provided is already associated with another account.",
                    "email": email
                },
                message="The email address already exists in the system. Please provide a different email address."
            )

        default_language = user_profile.get("default_language")
        language_config = get_language_config(language=default_language)

        vault_manager_object = VaultServiceManager()

        login_success, success, token_hash, token_secret_path, otp_counter, expiry, user_email, message, user_blocked, remaining_hour, remaining_minutes = vault_manager_object.authenticate_otp(
            otp=email_otp, token_hash=token_hash)
        
        if user_blocked:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "USER_BLOCKED",
                    "error": "Your account has been blocked. Please contact support for further assistance."
                },
                message="Your account is blocked. Please contact support for assistance."
            )

        if not login_success and otp_counter > 0:

            # if otp_counter == 1:
            #     message = language_config.get(
            #         'otp_failed_one_time_message')
            # elif otp_counter in [2, 3]:
            #     message = language_config.get('otp_failed_two_three_time_message').format(
            #         otp_counter, Constants.OTP_MAX_TRIES)
            # elif otp_counter == 4:
            #     message = language_config.get('otp_failed_four_time_message').format(
            #         otp_counter, Constants.OTP_MAX_TRIES)
            if otp_counter < Constants.OTP_MAX_TRIES:
                message = language_config.get(
                    'Invalid_otp_please_try_again')
            else:  # ATTEMPT 5
                # otp_block_error_minute_message
                if remaining_hour == 0 and remaining_minutes > 0:
                    message = language_config.get(
                        'otp_block_error_minute_message').format(remaining_minutes)
                else:
                    message = language_config.get('otp_block_error_message').format(
                        remaining_hour, remaining_minutes)

        if login_success and success:
            query = {
                'user_id': ObjectId(user_id),
                'is_primary_profile': True,
                'is_active': True,
                "email": user_profile.get("email")
            }
            mongodb_service_manager_object = MongoDBServiceManager()
            user_profiles_collection = MongoDBCollections.USER_PROFILE_COLLECTION
            profile_result = mongodb_service_manager_object.update_document(
                collection_name=user_profiles_collection,
                query=query,
                update_data={"email": email}
            )

            query_user = {
                '_id': ObjectId(user_id),
                'is_active': True
            }

            user_collection = MongoDBCollections.USER_COLLECTION
            user_result = mongodb_service_manager_object.update_document(
                collection_name=user_collection,
                query=query_user,
                update_data={"email": email}
            )

            if not profile_result or not user_result:
                return ApiResponse.not_found(
                    response=response,
                    data={
                        "error_code": "PROFILE_OR_USER_NOT_FOUND",
                        "error": "The update operation failed because either the user profile or user record could not be found.",
                        # "profile_id": profile_id,
                        "message": "The user profile or user record was not found. Please check the profile ID and try again."
                    },
                    debug_info={
                        "exception": "ProfileOrUserNotFoundException",
                        "detail": "Update attempt failed. No matching user profile"
                    },
                    message="Mobile number update failed. Please ensure that the profile exists and try again."
                )

            # projection = {
            #     "username": 1,
            #     "first_name": 1,
            #     "last_name":1,
            #     "full_name": 1,
            #     "gender": 1,
            #     "date_of_birth": 1,
            #     "birth_time": 1,
            #     "place_of_birth": 1,
            #     "country_code": 1,
            #     "mobile_number": 1,
            #     "email": 1,
            #     "default_language": 1,
            #     "default_astrology": 1,
            #     "is_primary_profile": 1,
            #     "profile_image_url": 1,
            #     "panchang_preferred_location": 1,
            #     "planetary_positions_location": 1
            # }
            # profile = fetch_user_profile(query=query, projection=projection)

            # if profile:
            #     profile['profile_id'] = str(profile.pop('_id'))

            # if 'panchang_preferred_location' not in profile:
            #     profile['panchang_preferred_location'] = profile.get('place_of_birth', {})

            # if 'planetary_positions_location' not in profile:
            #     profile['planetary_positions_location'] = profile.get('place_of_birth', {})

            message = language_config.get('email_updated_successfully_message')

            return ApiResponse.success(response=response, data={"message": "The email address has been updated successfully."}, message=message)
        else:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "INVALID_OTP",
                    "error": message
                },
                message=message
            )


class MobileUpdateView(APIView):
    """
    View to handle mobile number update requests for user profiles.

    Attributes:
        authentication_classes: Specifies the authentication class to be used.
        permission_classes: Specifies the permission class to be used.
        serializer_class: Specifies the serializer class for validating input data.
    """
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.MobileUpdateSerializer

    @extend_schema(
        tags=["Mobile Authentication APIs"],
        description='Endpoint to initiate the process of updating a user\'s mobile number. Sends a verification OTP to the new mobile number.',
        summary='Initiate Mobile Number Update',
        # parameters=[serializers.ProfileIdInputSerializer]
    )
    def post(self, request, *args, **kwargs):
        """
        Handle POST request to initiate email update.

        Args:
            request: The HTTP request object containing user data.
            profile_id: The ID of the user profile to be updated.

        Returns:
            Response object with status and message.
        """
        response = Response()

        user_id = request.user.get('id', None)
        # profile_id = request.query_params.get('profile_id', None)

        # Validate input parameters.
        if not ValidationHelper.validate_object_id(object_id=user_id):
            return ApiResponse.auth_failed(
                response=response,
                data={
                    "error_code": "INVALID_USER_ID",
                    "error": "You do not have permission to perform this action.",
                    "user_id": user_id
                },
                debug_info={
                    "exception": "InvalidUserIDException",
                    "detail": "The provided user ID '{}' is invalid or unauthorized.".format(user_id)
                },
                message="Permission denied. Please check your credentials or contact support."
            )

        # if not ValidationHelper.validate_object_id(object_id=profile_id):
        #     return ApiResponse.error(
        #         response=response,
        #         data={
        #             "error_code": "INVALID_PROFILE_ID",
        #             "error": "The profile you are trying to access is unavailable.",
        #             "profile_id": profile_id
        #         },
        #         debug_info={
        #             "exception": "InvalidProfileIDException",
        #             "detail": "Profile ID '{}' is invalid or does not exist.".format(profile_id)
        #         },
        #         message="We couldn't find your profile. Please try again or contact support if the issue persists."
        #     )

        country_code = request.data.get('country_code', None)
        user_mobile_number = request.data.get('mobile_number', None)

        if not country_code:
            return ApiResponse.error(response=response, data={"error": "Country code is required"}, message="Country code is required")

        if not user_mobile_number:
            return ApiResponse.error(response=response, data={"error": "Mobile number is required"}, message="Mobile number is required")

        if not ValidationHelper.validate_mobile_number(mobile_number=user_mobile_number):
            return ApiResponse.error(response=response, data={"error": f"Invalid mobile number: {user_mobile_number}"}, message="Invalid mobile number.")

        token = extract_token(request=request)
        extracted_payload = extract_jwt_payload(token=token)

        token_hash = extracted_payload.get('token_key')

        projection = {"default_language": 1, "mobile_number": 1}
        query = {
            # '_id': ObjectId(profile_id),
            'user_id': ObjectId(user_id),
            'is_primary_profile': True,
            'is_active': True,
        }
        user_profile = fetch_user_profile(query=query, projection=projection)

        if not user_profile:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "PROFILE_NOT_FOUND",
                    "error": "Profile not found."
                },
                message="Profile not found."
            )

        if "mobile_number" in user_profile and user_mobile_number == user_profile.get("mobile_number"):
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "MOBILE_NUMBER_ALREADY_EXISTS",
                    "error": "The mobile number you provided is already associated with this user profile.",
                    "existing_mobile_number": user_profile.get("mobile_number")
                },
                message="The mobile number you provided already exists in the system. Please provide a different number."
            )

        projection = {"user_id": 1, "mobile_number": 1}
        query = {
            'user_id': {'$ne': ObjectId(user_id)},  # user_id should not match
            'is_primary_profile': True,
            'is_active': True,
            'mobile_number': user_mobile_number
        }

        users_with_same_profile = fetch_user_profile(
            query=query, projection=projection)

        if users_with_same_profile:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "MOBILE_NUMBER_ALREADY_EXISTS",
                    "error": "The mobile number you provided is already associated with another user profile.",
                    "existing_mobile_number": user_profile.get("mobile_number")
                },
                message="The mobile number you provided already exists in the system. Please provide a different number."
            )

        default_language = user_profile.get("default_language")
        language_config = get_language_config(language=default_language)

        user_mobile_number_with_country_code = [
            f"{country_code}{user_mobile_number}"]

        verification_status = send_verification_otp_sms(
            mobile_number=user_mobile_number_with_country_code, token_hash=token_hash, language=default_language)

        if not verification_status:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "VERIFICATION_EMAIL_SEND_FAILED",
                    "error": "There was an issue sending the verification email. Please try again later or contact support if the issue persists."
                },
                message="Failed to send the verification email. Please try again later or contact support if the problem continues."
            )

        input_dict = {'mobile_number': user_mobile_number, 'country_code': country_code, 'iat': int(
            datetime.now().timestamp()), 'expiry': get_expiry_timestamp(expire_in_mins=10)}
        otp_token = dict_to_base64(input_dict=input_dict)

        message = language_config.get(
            'verification_sms_sent_successfully_message')

        return ApiResponse.success(response=response, data={'otp_token': otp_token}, message=message)


class VerifyMobileOTPView(APIView):
    """
    View to handle the verification of OTP for mobile number updates.

    Attributes:
        authentication_classes: Specifies the authentication class to be used.
        permission_classes: Specifies the permission class to be used.
        serializer_class: Specifies the serializer class for validating input data.
    """
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.VerifyEmailOTPSerializer

    @extend_schema(
        tags=["Mobile Authentication APIs"],
        description='Endpoint to verify the OTP sent to the user\'s mobile number for updating the mobile.',
        summary="Verify Mobile Number OTP",
        # parameters=[serializers.ProfileIdInputSerializer]
    )
    def post(self, request, *args, **kwargs):
        """
        Handle POST request to verify mobile number update OTP.

        Args:
            request: The HTTP request object containing user data.
            profile_id: The ID of the user profile to be updated.

        Returns:
            Response object with status and message.
        """
        response = Response()

        error_msg = 'Invalid OTP'
        user_input = request.data

        user_id = request.user.get('id')
        # profile_id = request.query_params.get('profile_id', None)

        # Validate input parameters.
        if not ValidationHelper.validate_object_id(object_id=user_id):
            return ApiResponse.auth_failed(
                response=response,
                data={
                    "error_code": "INVALID_USER_ID",
                    "error": "You do not have permission to perform this action.",
                    "user_id": user_id
                },
                debug_info={
                    "exception": "InvalidUserIDException",
                    "detail": "The provided user ID '{}' is invalid or unauthorized.".format(user_id)
                },
                message="Permission denied. Please check your credentials or contact support."
            )

        # if not ValidationHelper.validate_object_id(object_id=profile_id):
        #     return ApiResponse.error(
        #         response=response,
        #         data={
        #             "error_code": "INVALID_PROFILE_ID",
        #             "error": "The profile you are trying to access is unavailable.",
        #             "profile_id": profile_id
        #         },
        #         debug_info={
        #             "exception": "InvalidProfileIDException",
        #             "detail": "Profile ID '{}' is invalid or does not exist.".format(profile_id)
        #         },
        #         message="We couldn't find your profile. Please try again or contact support if the issue persists."
        #     )

        # Check for missing required fields
        missing_required_fields = ValidationHelper.validate_required_fields(
            user_input=user_input, required_fields=['otp', 'otp_token'])

        if missing_required_fields:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "MISSING_REQUIRED_FIELDS",
                    "error": "One or more required fields are missing. Missing fields: {}".format(", ".join(missing_required_fields)),
                    "missing_fields": missing_required_fields
                },
                debug_info={
                    "exception": "MissingRequiredFieldsException",
                    "detail": "The following required fields are missing: {}".format(", ".join(missing_required_fields))
                },
                message="Some required fields are missing. Please provide all required information."
            )

        email_otp = request.data.get('otp', None)
        otp_token = request.data.get('otp_token', None)

        if not email_otp or not otp_token:
            return ApiResponse.error(response, data={"error": error_msg}, message=error_msg)

        user_data = base64_to_dict(base64_str=otp_token)

        expiry = user_data.get('expiry', None)
        iat = user_data.get('iat', None)

       # Check if OTP is expired
        if not expiry or (int(round(timezone.now().timestamp())) > expiry and (int(round(timezone.now().timestamp())) - iat) > 300):
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "OTP_EXPIRED",
                    "error": "The OTP has expired. Please request a new OTP.",
                    "expiry_timestamp": expiry,
                    "current_timestamp": int(round(timezone.now().timestamp()))
                },
                debug_info={
                    "exception": "OtpExpiredException",
                    "detail": "OTP expired check failed. Expiry timestamp: {}, Current timestamp: {}, Issued at: {}".format(expiry, int(round(timezone.now().timestamp())), iat)
                },
                message="The OTP you entered has expired. Please request a new OTP and try again."
            )

        # Validate mobile number
        country_code = user_data.get('country_code', None)
        mobile_number = user_data.get('mobile_number', None)

        if not ValidationHelper.validate_mobile_number(mobile_number=mobile_number):
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "INVALID_MOBILE_NUMBER",
                    "error": f"The mobile number '{mobile_number}' is invalid. Please check and enter a valid number.",
                    "mobile_number": mobile_number
                },
                debug_info={
                    "exception": "InvalidMobileNumberException",
                    "detail": "The provided mobile number '{}' is invalid.".format(mobile_number)
                },
                message="The mobile number you entered is invalid. Please provide a valid number and try again."
            )

        token = extract_token(request=request)
        extracted_payload = extract_jwt_payload(token=token)

        token_hash = extracted_payload.get('token_key')

        projection = {"default_language": 1, "mobile_number": 1}
        query = {
            # '_id': ObjectId(profile_id),
            'user_id': ObjectId(user_id),
            'is_primary_profile': True,
            'is_active': True,
        }

        user_profile = fetch_user_profile(query=query, projection=projection)
        if not user_profile:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "PROFILE_NOT_FOUND",
                    "error": "Profile not found."
                },
                message="Profile not found."
            )

        if "mobile_number" in user_profile and mobile_number == user_profile.get("mobile_number"):
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "MOBILE_NUMBER_ALREADY_EXISTS",
                    "error": "The provided mobile number is already associated with this user profile.",
                    "mobile_number": mobile_number
                },
                debug_info={
                    "exception": "MobileNumberAlreadyExistsException",
                    "detail": "Attempted to add a mobile number that is already associated with the user profile."
                },
                message="The mobile number you entered is already associated with this user profile. Please provide a different number."
            )

        projection = {"user_id": 1, "mobile_number": 1}
        query = {
            'user_id': {'$ne': ObjectId(user_id)},  # user_id should not match
            'is_primary_profile': True,
            'is_active': True,
            'mobile_number': mobile_number
        }

        users_with_same_profile = fetch_user_profile(
            query=query, projection=projection)

        if users_with_same_profile:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "MOBILE_NUMBER_ALREADY_EXISTS",
                    "error": "The mobile number you provided is already associated with another user profile.",
                    "existing_mobile_number": user_profile.get("mobile_number")
                },
                message="The mobile number you provided already exists in the system. Please provide a different number."
            )

        default_language = user_profile.get("default_language")
        language_config = get_language_config(language=default_language)

        vault_manager_object = VaultServiceManager()

        login_success, success, token_hash, token_secret_path, otp_counter, expiry, user_email, message, user_blocked, remaining_hour, remaining_minutes = vault_manager_object.authenticate_otp(
            otp=email_otp, token_hash=token_hash)

        if user_blocked:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "USER_BLOCKED",
                    "error": "Your account has been blocked. Please contact support for further assistance."
                },
                message="Your account is blocked. Please contact support for assistance."
            )

        if not login_success and otp_counter > 0:

            # if otp_counter == 1:
            #     message = language_config.get(
            #         'otp_failed_one_time_message')
            # elif otp_counter in [2, 3]:
            #     message = language_config.get('otp_failed_two_three_time_message').format(
            #         otp_counter, Constants.OTP_MAX_TRIES)
            # elif otp_counter == 4:
            #     message = language_config.get('otp_failed_four_time_message').format(
            #         otp_counter, Constants.OTP_MAX_TRIES)
            if otp_counter < Constants.OTP_MAX_TRIES:
                message = language_config.get(
                    'Invalid_otp_please_try_again')
            else:  # ATTEMPT 5
                # otp_block_error_minute_message
                if remaining_hour == 0 and remaining_minutes > 0:
                    message = language_config.get(
                        'otp_block_error_minute_message').format(remaining_minutes)
                else:
                    message = language_config.get('otp_block_error_message').format(
                        remaining_hour, remaining_minutes)

        if login_success and success:

            query = {
                'user_id': ObjectId(user_id),
                'is_primary_profile': True,
                'is_active': True,
                'mobile_number': user_profile.get("mobile_number")
            }
            mongodb_service_manager_object = MongoDBServiceManager()
            user_profiles_collection = MongoDBCollections.USER_PROFILE_COLLECTION
            profile_result = mongodb_service_manager_object.update_document(
                collection_name=user_profiles_collection,
                query=query,
                update_data={"country_code": country_code,
                             "mobile_number": mobile_number}
            )

            query_user = {
                '_id': ObjectId(user_id),
                'is_active': True
            }

            user_collection = MongoDBCollections.USER_COLLECTION
            user_result = mongodb_service_manager_object.update_document(
                collection_name=user_collection,
                query=query_user,
                update_data={"country_code": country_code,
                             "mobile_number": mobile_number}
            )

            if not profile_result or not user_result:
                return ApiResponse.not_found(
                    response=response,
                    data={
                        "error_code": "PROFILE_OR_USER_NOT_FOUND",
                        "error": "The update operation failed because either the user profile or user record could not be found.",
                        # "profile_id": profile_id,
                        "message": "The user profile or user record was not found. Please check the profile ID and try again."
                    },
                    debug_info={
                        "exception": "ProfileOrUserNotFoundException",
                        "detail": "Update attempt failed. No matching user profile"
                    },
                    message="Mobile number update failed. Please ensure that the profile exists and try again."
                )

            # projection = {
            #     "username": 1,
            #     "first_name": 1,
            #     "last_name":1,
            #     "full_name": 1,
            #     "gender": 1,
            #     "date_of_birth": 1,
            #     "birth_time": 1,
            #     "place_of_birth": 1,
            #     "country_code": 1,
            #     "mobile_number": 1,
            #     "email": 1,
            #     "default_language": 1,
            #     "default_astrology": 1,
            #     "is_primary_profile": 1,
            #     "profile_image_url": 1,
            #     "panchang_preferred_location": 1,
            #     "planetary_positions_location": 1
            # }
            # profile = fetch_user_profile(query=query, projection=projection)

            # if profile:
            #     profile['profile_id'] = str(profile.pop('_id'))

            # if 'panchang_preferred_location' not in profile:
            #     profile['panchang_preferred_location'] = profile.get('place_of_birth', {})

            # if 'planetary_positions_location' not in profile:
            #     profile['planetary_positions_location'] = profile.get('place_of_birth', {})

            message = language_config.get(
                'mobile_number_updated_successfully_message')

            return ApiResponse.success(response=response, data={"message": "Mobile number updated successfully."}, message=message)
        else:
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "INVALID_OTP",
                    "error": message
                },
                message=message
            )


class DeleteAccountView(APIView):
    """
    View to handle account deletion requests.

    Attributes:
        authentication_classes: Specifies the authentication class to be used.
        permission_classes: Specifies the permission class to be used.
        serializer_class: Specifies the serializer class for validating input data.
    """

    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = None

    @extend_schema(
        tags=["Account APIs"],
        description='',
        summary="",
    )
    def delete(self, request, *args, **kwargs):
        """
        Deletes a user account.

        Args:
            request: The HTTP request object.

        Returns:
            JsonResponse: A JSON response indicating the result of the account deletion request.
        """
        try:
            response = Response()

            user_id = request.user.get('id')

            # Validate input parameters.
            if not ValidationHelper.validate_object_id(object_id=user_id):
                return ApiResponse.auth_failed(
                    response=response,
                    data={
                        "error_code": "INVALID_USER_ID",
                        "error": "You do not have permission to perform this action.",
                        "user_id": user_id
                    },
                    debug_info={
                        "exception": "InvalidUserIDException",
                        "detail": "The provided user ID '{}' is invalid or unauthorized.".format(user_id)
                    },
                    message="Permission denied. Please check your credentials or contact support."
                )
                
            # Update user document to deactivate account
            mongodb_service_manager_object = MongoDBServiceManager()
            user_collection = MongoDBCollections.USER_COLLECTION

            query = {
                '_id': ObjectId(user_id),
                'is_active': True
            }

            update_result = mongodb_service_manager_object.update_document(
                collection_name=user_collection,
                query=query,
                update_data={'is_active': False}
            )

            if not update_result:
                return ApiResponse.not_found(
                    response=response,
                    data={
                        "error_code": "USER_NOT_FOUND",
                        "error": "User account not found or already deactivated",
                        "user_id": user_id
                    },
                    message="Account deactivation failed. Please try again or contact support."
                )

            # Also deactivate all associated user profiles
            user_profiles_collection = MongoDBCollections.USER_PROFILE_COLLECTION
            profile_query = {
                'user_id': ObjectId(user_id),
                'is_active': True
            }

            mongodb_service_manager_object.update_document(
                collection_name=user_profiles_collection,
                query=profile_query,
                update_data={'is_active': False},
                update_many=True
            )

            # Let's delete vault documents as well
            token = extract_token(request)
            prepare_jwt_data = extract_jwt_payload(token)

            token_id = prepare_jwt_data["id"]
            token_path = prepare_jwt_data["path"]
            
            valut_client = VaultServiceManager()
           
            valut_client.delete_old_token(token_path)
            valut_client.delete_old_token(f"{settings.VAULT_USER_CRED_BUCKET}/{token_id}")

            # Let's delete all auth tokens from KeyDB
            keydb_manager = KeyDBServiceManager(db_index=settings.AUTH_DB_INDEX)
            keys = keydb_manager.keys(pattern=f"*:{user_id}")
            if keys:
                # Delete all keys matching the pattern at once using pipeline
                pipeline = keydb_manager.client.pipeline()
                for key in keys:
                    pipeline.delete(key)
                pipeline.execute()
            
            return ApiResponse.success(response=response, data={"message": "Account deleted successfully."})
        except Exception as e:
            get_traceback_str(e)
            raise e


class SearchAPI(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.ResponseCitySearchSerializer

    # @log_execution_time
    @extend_schema(
        tags=["Search API"],
        description="Search city name and information",
        summary="City search API",
        parameters=[
            serializers.UserLanguageInputSerializer,
            serializers.SearchInputSerializer,
            serializers.PageNumberSerializer
        ],
    )
    def get(self, request, format=None):
        try:
            response = Response()
            user_id = request.user.get('id')

            if not ValidationHelper.validate_object_id(object_id=user_id):
                return ApiResponse.auth_failed(response, data={"error": "You do not have to permission to perform this action"})

            query = request.query_params.get('q', '')
            page_number = int(request.query_params.get('page', 1))

            if not query:
                return ApiResponse.error(response=response, data={"error": "No search query provided."}, message="No search query provided.")

            world_cities_collection = MongoDBCollections.WORLD_CITIES_COLLECTION
            mongodb_service_manager_object = MongoDBServiceManager()

            pipeline = self.prepare_search_pipeline(
                search_string=query, page_number=page_number)

            if not pipeline:
                return ApiResponse.success(response=response, data=[], message="No result found")

            results = mongodb_service_manager_object.list_documents_with_aggregate(
                collection_name=world_cities_collection, pipeline=pipeline, skip_count=0, page_size=20)

            if not results:
                return ApiResponse.success(response=response, data=[], message="No result found")

            return ApiResponse.success(response=response, data=results)

        except Exception as exception:
            import traceback
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"

            return ApiResponse.internal_server_error(response=response, data={'error': 'Something went wrong.', 'exception': str(exception)}, traceback_info=traceback_info, exception_class=exception_class, exception_info=exception_info)

        finally:
            try:
                if mongodb_service_manager_object:
                    mongodb_service_manager_object.disconnect()
            except Exception:
                pass

    def prepare_search_pipeline(self, search_string, page_number):

        try:

            PAGE_SIZE = 20
            skip = (page_number - 1) * PAGE_SIZE

            pipeline = [
                {
                    '$search': {
                        'index': 'city_display_name_index',
                        'compound': {
                            'should': [
                                {
                                    'autocomplete': {
                                        'path': 'display_name',
                                        'query': f'{search_string}',
                                        'fuzzy': {
                                            'maxEdits': 2,
                                            'prefixLength': 7,
                                            'maxExpansions': 256
                                        }
                                    }
                                }, {
                                    'text': {
                                        'query': f'{search_string}',
                                        'path': {
                                            'wildcard': 'display_name.*'
                                        }
                                    }
                                }
                            ]
                        }
                    }
                }, {
                    '$project': {
                        "_id": 0,
                        "id": 1,
                        "display_name": 1,
                        "city_name": 1,
                        "state_name": 1,
                        "country_name": 1,
                        "latitude": 1,
                        "longitude": 1,
                        "iso2": 1,
                        # "iso3": 0,
                        "timezone": 1,
                        "utc_offset": 1,
                    }
                }, {
                    '$skip': skip
                }, {
                    '$limit': PAGE_SIZE
                }
            ]

            return pipeline
        except Exception as e:
            error = str(e)
            logger.error(f"FETCH SEARCH RESULT ERROR : {error}")
            get_traceback_str(error)
            return None


class GeoLocationSearchAPI(APIView):

    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.ResponseCitySearchSerializer

    # timeout = 300

    # @log_execution_time
    @extend_schema(
        tags=["Search API"],
        description="Search city name and information",
        summary="City search API",
        parameters=[
            serializers.UserLanguageInputSerializer,
            serializers.SearchInputSerializer,
            serializers.PageNumberSerializer
        ],
    )
    def get(self, request, format=None):
        try:
            response = Response()
            user_id = request.user.get('id')

            if not ValidationHelper.validate_object_id(object_id=user_id):
                return ApiResponse.auth_failed(response, data={"error": "You do not have to permission to perform this action"})

            query = request.query_params.get('q', '')
            language = request.query_params.get('language', '')
            # page_number = int(request.query_params.get('page', 1))

            geo_location_service_manager_object = GeolocationServiceManager()
            success, result = geo_location_service_manager_object.get_autocomplete_location(
                query=query, language=language)

            if not result:
                return ApiResponse.success(response=response, data=[], message="No result found")

            if not success and result:
                return ApiResponse.error(response=response, data=result, message="No result found")

            return ApiResponse.success(response=response, data=result)

        except Exception as exception:
            import traceback
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"
            print(f"==>> traceback_info: {traceback_info}")
            print(f"==>> exception_class: {exception_class}")
            print(f"==>> exception_info: {exception_info}")

            # return ApiResponse.internal_server_error(response=response, data={'error': 'Something went wrong.', 'exception': str(exception)}, traceback_info=traceback_info, exception_class=exception_class, exception_info=exception_info)
            raise exception


class SearchPlaceDetailsAPI(APIView):

    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.ResponseCitySearchSerializer

    # timeout = 300

    # @log_execution_time
    @extend_schema(
        tags=["Search API"],
        description="Search city name and information",
        summary="Search place details API",
        parameters=[
            serializers.PlaceIdInputSerializer,
        ],
    )
    def get(self, request, format=None):
        try:
            response = Response()
            user_id = request.user.get('id')

            if not ValidationHelper.validate_object_id(object_id=user_id):
                return ApiResponse.auth_failed(response, data={"error": "You do not have to permission to perform this action"})

            place_id = request.query_params.get('place_id', '')

            geo_location_service_manager_object = GeolocationServiceManager()
            success, result = geo_location_service_manager_object.get_place_details_location(
                place_id=place_id)

            if not result:
                return ApiResponse.success(response=response, data=[], message="No result found")

            if not success and result:
                return ApiResponse.error(response=response, data=result, message="No result found")

            return ApiResponse.success(response=response, data=result)

        except Exception as exception:
            import traceback
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"
            print(f"==>> traceback_info: {traceback_info}")
            print(f"==>> exception_class: {exception_class}")
            print(f"==>> exception_info: {exception_info}")

            # return ApiResponse.internal_server_error(response=response, data={'error': 'Something went wrong.', 'exception': str(exception)}, traceback_info=traceback_info, exception_class=exception_class, exception_info=exception_info)
            raise exception

    # def prepare_search_pipeline(self, search_string, page_number):

    #     try:

    #         PAGE_SIZE = 20
    #         skip = (page_number - 1) * PAGE_SIZE

    #         pipeline = [
    #             {
    #                 '$search': {
    #                     'index': 'city_display_name_index',
    #                     'compound': {
    #                         'should': [
    #                             {
    #                                 'autocomplete': {
    #                                     'path': 'display_name',
    #                                     'query': f'{search_string}',
    #                                     'fuzzy': {
    #                                         'maxEdits': 2,
    #                                         'prefixLength': 7,
    #                                         'maxExpansions': 256
    #                                     }
    #                                 }
    #                             }, {
    #                                 'text': {
    #                                     'query': f'{search_string}',
    #                                     'path': {
    #                                         'wildcard': 'display_name.*'
    #                                     }
    #                                 }
    #                             }
    #                         ]
    #                     }
    #                 }
    #             }, {
    #                 '$project': {
    #                     "_id": 0,
    #                     "id": 1,
    #                     "display_name": 1,
    #                     "city_name": 1,
    #                     "state_name": 1,
    #                     "country_name": 1,
    #                     "latitude": 1,
    #                     "longitude": 1,
    #                     "iso2": 1,
    #                     # "iso3": 0,
    #                     "timezone": 1,
    #                     "utc_offset": 1,
    #                 }
    #             }, {
    #                 '$skip': skip
    #             }, {
    #                 '$limit': PAGE_SIZE
    #             }
    #         ]

    #         return pipeline
    #     except Exception as e:
    #         error = str(e)
    #         logger.error(f"FETCH SEARCH RESULT ERROR : {error}")
    #         get_traceback_str(error)
    #         return None


class ProfileImageUploadView(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.ImageUploadSerializer

    @extend_schema(
        tags=["User Profile"],
        description="",
        summary=""
    )
    def post(self, request, *args, **kwargs):

        try:

            response = Response()
            image_data_base64_encode = request.data.get('image')
            profile_id = request.data.get('profile_id')

            user_id = request.user.get('id')

            if not ValidationHelper.validate_object_id(object_id=user_id):
                return ApiResponse.auth_failed(response, data={"error": "You do not have to permission to perform this action"})

            if not ValidationHelper.validate_object_id(object_id=profile_id):
                return ApiResponse.error(response, data={"error": f"Invalid profile ID : {profile_id}"}, message="Invalid profile ID")

            if not image_data_base64_encode:
                return Response({'error': 'No image data provided'}, status=status.HTTP_400_BAD_REQUEST)

            try:
                image_data_base64_encode_str = ''.join(
                    image_data_base64_encode.split(",")[1:])
                image_data_base64_decode = base64.b64decode(
                    image_data_base64_encode_str)

            except Exception as e:
                return Response({'error': 'Invalid image data'}, status=status.HTTP_400_BAD_REQUEST)

            s3_service_manager_object = S3ServiceManager()

            file_name = s3_service_manager_object.generate_filename()

            object_path = f"{settings.AWS_S3_PROFILE_IMAGE_UPLOAD_PATH}{file_name}"

            success = s3_service_manager_object.put_file(
                file_data=image_data_base64_decode, object_name=object_path)

            if success:
                file_url = s3_service_manager_object.fetch_file(
                    file_name=object_path)

                query = {
                    '_id': ObjectId(profile_id),
                    'user_id': ObjectId(user_id),
                    'is_active': True
                }

                update_data = {
                    'profile_image_url': file_url
                }

                user_profile_collection = MongoDBCollections.USER_PROFILE_COLLECTION
                mongodb_service_manager_object = MongoDBServiceManager()
                mongodb_service_manager_object.update_document(
                    collection_name=user_profile_collection, query=query, update_data=update_data)

                response_data = {'image_url': file_url}

                return ApiResponse.success(response=response, data=response_data, message="Image uploaded successfully")
            else:
                return ApiResponse.error(response=response, data={'error': 'Failed to upload image'}, message="Failed to upload image")
        except Exception as exception:
            import traceback
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"

            return ApiResponse.internal_server_error(response=response, data={'error': 'Something went wrong.', 'exception': str(exception)}, traceback_info=traceback_info, exception_class=exception_class, exception_info=exception_info)

        finally:
            try:
                if mongodb_service_manager_object:
                    mongodb_service_manager_object.disconnect()
            except Exception:
                pass


class SearchGeolocationAPIView(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.ResponseLocationSearchSerializer

    @staticmethod
    def validate_request_data(request_data):
        city = request_data.get('city_name')
        state = request_data.get('state_name')
        country = request_data.get('country_name')
        pincode = request_data.get('pincode')

        if not city:
            return False, {'error': 'City Name is required.'}
        if not state:
            return False, {'error': 'State Name is required.'}
        if not country:
            return False, {'error': 'Country Name is required.'}
        if not pincode:
            return False, {'error': 'Pincode is required.'}
        # if not ValidationHelper.validate_pincode(pincode):
        #     return False, {'error': 'Invalid pincode format. Must be 6 digits.'}

        return True, {
            'city': city,
            'state': state,
            'country': country,
            'pincode': pincode
        }

    @staticmethod
    def fetch_geolocation(city, state, country, pincode):
        geolocation_service = GeolocationServiceManager()
        location_data = geolocation_service.get_geolocation(
            city, state, country, pincode)
        return location_data

    @extend_schema(
        tags=["Search API"],
        description="",
        summary="",
        request=serializers.LocationSearchSerializer
    )
    @log_execution_time
    def post(self, request, *args, **kwargs):
        response = Response()
        try:
            user_id = request.user.get('id')

            if not ValidationHelper.validate_object_id(object_id=user_id):
                return ApiResponse.auth_failed(response, data={"error": "You do not have permission to perform this action"})

            is_valid, validation_data = self.validate_request_data(
                request.data)
            if not is_valid:
                return ApiResponse.error(response, data=validation_data)

            search_query = {
                'city_name': {'$regex': f"^{validation_data.get('city')}$", '$options': 'i'},
                'state_name': {'$regex': f"^{validation_data.get('state')}$", '$options': 'i'},
                'country_name': {'$regex': f"^{validation_data.get('country')}$", '$options': 'i'}
            }

            location_response = self._get_location_response(
                search_query, validation_data)
            if location_response is None:
                return ApiResponse.error(response, data={'error': 'Failed to fetch geolocation data'}, message="Failed to fetch geolocation data")

            self._clean_response(location_response)
            return ApiResponse.success(response=response, data=location_response)

        except Exception as exception:
            import traceback
            get_traceback_str(e)
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"

            return ApiResponse.internal_server_error(response=response, data={'error': 'Something went wrong.', 'exception': str(exception)}, traceback_info=traceback_info, exception_class=exception_class, exception_info=exception_info)

    def _get_location_response(self, search_query, validation_data):
        world_cities_result = WorldCitiesModel.get_location(query=search_query)

        if world_cities_result:
            return world_cities_result

        location_data = self.fetch_geolocation(
            validation_data.get('city'),
            validation_data.get('state'),
            validation_data.get('country'),
            validation_data.get('pincode')
        )

        if not location_data:
            return None

        location_data.update({
            'id': self.generate_unique_id(10),
            "city_name": validation_data.get('city').capitalize(),
            "state_name": validation_data.get('state').capitalize(),
            "country_name": validation_data.get('country').capitalize(),
        })

        updated_search_query = {
            'city_name': location_data.get('city_name'),
            'state_name': location_data.get('state_name'),
            'country_name': location_data.get('country_name')
        }

        world_cities_result = WorldCitiesModel.get_location(
            query=updated_search_query)
        if not world_cities_result:
            WorldCitiesModel.save_location(payload=location_data)
            return location_data

        return world_cities_result

    def _clean_response(self, location_response):
        for key in ['_id', 'created_at', 'updated_at']:
            location_response.pop(key, None)

    def generate_unique_id(self, length=10):
        # Ensure the first digit is not 0 to maintain 10 digits
        first_digit = random.randint(1, 9)
        remaining_digits = random.choices(range(10), k=length - 1)

        # Combine the first digit with the remaining random digits
        unique_id = str(first_digit) + ''.join(map(str, remaining_digits))

        return unique_id


class UpdateUserLocationAPIView(APIView):

    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.ResponseCitySearchSerializer

    # @log_execution_time
    @extend_schema(
        tags=["User Profile"],
        description="User location update",
        summary="Update the user location API",
    )
    def get(self, request, format=None):
        try:
            response = Response()
            user_id = request.user.get('id')

            if not ValidationHelper.validate_object_id(object_id=user_id):
                return ApiResponse.auth_failed(response, data={"error": "You do not have to permission to perform this action"})

            # Start the background task
            thread = threading.Thread(
                target=self.update_user_location, args=(request, user_id,))
            thread.start()

            return ApiResponse.success(response=response, data={"message": "Location update in progress"})

        except Exception as exception:
            import traceback
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"

            return ApiResponse.internal_server_error(response=response, data={'error': 'Something went wrong.', 'exception': str(exception)}, traceback_info=traceback_info, exception_class=exception_class, exception_info=exception_info)

    def update_user_location(self, request, user_id):
        """
        Function to update user location in the database
        """
        try:

            user_profile_collection = MongoDBCollections.USER_PROFILE_COLLECTION
            mongodb_service_manager_object = MongoDBServiceManager()

            member_profiles = mongodb_service_manager_object.list_documents(
                collection_name=user_profile_collection,
                filters={"user_id": ObjectId(user_id)},
                projection={'_id': 1, 'current_location': 1}
            )

            for member in member_profiles:
                member_id = member.get('_id')
                current_location = member.get('current_location', {})
                last_updated = current_location.get('last_updated')
                timezone = current_location.get('timezone')

                if timezone and last_updated:
                    can_update_loc = can_update_location(
                        timezone, last_updated)

                    if can_update_loc:
                        current_location_payload = self.get_current_location_data(
                            request)

                else:

                    current_location_payload = self.get_current_location_data(
                        request)

                query = {
                    "_id": ObjectId(member_id),
                    "user_id": ObjectId(user_id)
                }

                # Update user location
                update_data = {
                    "current_location": current_location_payload.get('current_location', {}),
                    "ip_address": current_location_payload.get('ip_address', ''),
                }

                updated_document = mongodb_service_manager_object.update_document(
                    collection_name=user_profile_collection,
                    query=query,
                    update_data=update_data
                )

                print('updated_document: ', updated_document)
                print("User location updated successfully")

        except Exception as exception:
            print(f"Error updating user location: {exception}")
            import traceback
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            print('traceback_info: ', traceback_info)
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"
            print('exception_class, exception_info: ',
                  exception_class, exception_info)

        finally:
            try:
                if mongodb_service_manager_object:
                    mongodb_service_manager_object.disconnect()
            except Exception:
                pass

    def get_current_location_data(self, request):
        try:
            payload = {}

            geoip_service_manager_object = GeoIPServiceManager()

            ip_address = geoip_service_manager_object.get_client_ip(request)

            success, geolocation = geoip_service_manager_object.get_location(
                ip_address)

            # True {'country': 'India', 'country_code': 'IN', 'region': 'Karnataka', 'city': 'Bengaluru', 'latitude': 12.9634, 'longitude': 77.5855, 'postal_code': '560008'}

            if success and geolocation:
                payload['current_location'] = geolocation
                tz = pytz.timezone(geolocation.get(
                    'timezone', settings.TIME_ZONE))
                payload['current_location']["last_updated"] = datetime.now(
                    tz=tz)
                payload['ip_address'] = ip_address
            else:
                raise Exception(
                    f"Unable to get current location for ip : {ip_address}")

            return payload
        except Exception as exception:
            print('exception: ', exception)
            import traceback
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            print('traceback_info: ', traceback_info)
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"
            print('exception_class, exception_info: ',
                  exception_class, exception_info)
            raise exception


class GlobalBannerConfigAPIView(APIView):
    authentication_classes = []
    permission_classes = []
    serializer_class = None

    @extend_schema(
        tags=["Banners APIs"],
        description="Returns the chart list ",
        summary="Returns the chart list"
    )
    # @log_execution_time
    def get(self, request, *args, **kwargs):
        try:
            response = Response()

            request_data = request.query_params.dict()
            default_language = request_data.get('language', 'en')
            currency = request_data.get('currency', 'INR')

            raw_banners_list = GlobalBannersModel.get_banners_list(
                default_language=default_language)
            
            banners_list = get_currency_wise_banners(raw_banners_list, currency, default_language)

            if banners_list:

                # charts = f"charts_{default_language}"

                return ApiResponse.success(
                    response=response,
                    data=banners_list  # .get(charts, [])
                )

            else:
                return ApiResponse.error(
                    response=response, data={'error': 'Something went wrong. Please try again.', }, message="Failed to fetch banners."
                )
        except Exception as e:
            print('Something went wrong. Please try again.')
            get_traceback_str(e)
            return ApiResponse.internal_server_error(
                response=response, data={'error': 'Something went wrong. Please try again.', 'exception': str(e)}, message="Failed to fetch banners."
            )
