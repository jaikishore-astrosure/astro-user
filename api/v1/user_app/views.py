from django.utils.translation import gettext as _
from datetime import datetime
from django.utils import timezone
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response

from api.v1.user_app import serializers
from api.v1.user_app.utils import (prepare_jwt_data_handler, create_jwt_token,
                               extract_token, extract_jwt_payload,
                               dict_to_base64, base64_to_dict,
                               authenticate, send_otp_over_mail, send_otp_over_sms, send_welcome_mail, send_verification_otp_mail)

from common.utils.mongo_utils import (save_or_get_user_device_token, 
                                     check_user_exists, create_user, update_user, create_user_profile, fetch_user_profile)

from common.services import (VaultServiceManager, MongoDBServiceManager, SocialLoginServiceManager)

from common import (CustomTokenAuthentication, OneFactorAuthentication, UserPermission, ValidationHelper)
from rest_framework.permissions import AllowAny

from config import Constants, MongoDBDocuments
from common.utils import (get_traceback_str, get_custom_utc_datetime, 
                          get_expiry_timestamp, mask_email, mask_mobile, 
                          ApiResponse, CookieService, get_language_config)

from bson import ObjectId
from icecream import ic as pretty_print

import logging
logger = logging.getLogger(__name__)

# Create your views here.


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
            return payload.get("email")
        
        elif payload.get("login_type") == "mobile_number":
            return payload.get("country_code") + payload.get("mobile_number")
        
        else:
            if payload.get("email"):
                return payload.get("email")
            
            if payload.get("mobile_number"):
                return payload.get("country_code") + payload.get("mobile_number")
            
            if payload.get("username"):
                return payload.get("username")

    @extend_schema(
        tags=["Authentication APIs"],
        description='User Login API',
        summary="User Login API",
    )
    def post(self, request, **kwargs):
        
        response = Response()
        
        payload = request.data.copy()
        
        required_fields = self.fetch_required_fields(payload)
        missing_fields = ValidationHelper.validate_required_fields(payload, required_fields)
        
        if missing_fields:
            return ApiResponse.error(
                response=response, 
                data={'missing_fields': missing_fields}, 
                message="Missing required fields"
            )
        
        login_type = payload.get("login_type")
        default_language = payload.get("default_language", "en")
        
        if not ValidationHelper.validate_language(default_language):
            return ApiResponse.error(
                response=response, 
                data={'message': 'Unsupported language. please choose a valid language.'},
                message='Unsupported language.'
            )
        
        admin_flag = payload.get("user_type") == "admin"

        if payload.get("login_type") == "mobile_number" and payload.get("mobile_number") and not ValidationHelper.validate_mobile_number(payload.get("mobile_number")):
            return ApiResponse.error(
                response=response, 
                data={'message': 'Invalid Mobile No. please enter a valid mobile number.'},
                message='Invalid Mobile No.'
            )
    
        if payload.get("login_type") == "email" and payload.get("email") and not ValidationHelper.validate_email(payload.get("email")):
            return ApiResponse.error(
                response=response, 
                data={'message': 'Invalid Email ID. please enter a valid Email ID.'},
                message='Invalid Email ID.'
            )

        registration_required = True
        target_cred = self.get_target_credentials(payload)
        
        user_email = payload.get("email")
        mobile_number = payload.get("mobile_number")
        
        print('target_cred: ', target_cred)

        if payload.get("is_social_login"):
            provider = payload.get("login_type")
            access_token = payload.get("access_token")
            
            social_login_result = SocialLoginServiceManager.verify_token(provider, access_token)
            print('social_login_result: ', social_login_result)
            
            if not social_login_result.get("success"):
                return ApiResponse.auth_failed(
                    response=response, 
                    data={'message': social_login_result.get("message")}
                )
            
            else:
                
                _id = social_login_result.get("data").get("id", None)
                user_email = social_login_result.get("data").get("email", None)
                mobile_number = social_login_result.get("data").get("mobile_number", None)
                
                payload['social_user_id'] = _id
                payload['email'] = user_email
                payload['mobile_number'] = mobile_number
                
                target_cred = user_email or mobile_number
                
        record = check_user_exists(user_email, mobile_number)

        print('record: ', record)
    
        if record:      
            user_id = str(record["_id"])
            projection = {"default_language": 1}
            
            user_profile = fetch_user_profile(user_id=user_id, projection=projection)
            print('user_profile: ', user_profile)
            
            default_language = user_profile.get("default_language")
            
        language_config = get_language_config(language=default_language)
        
        prepare_jwt_data = None
        token_hash = None
        user_blocked = False
        
        print('payload: ', payload)
        
        token_expiry = get_expiry_timestamp(expire_in_mins=10)
        
        extra_secret_data = {
            'target_cred': target_cred,
            'is_social_login': payload.get("is_social_login"),
            'login_type': payload.get("login_type"),
            'social_user_id': payload.get("social_user_id"),
            'mobile_number': payload.get("mobile_number"),
            'email': payload.get("email"),
            'is_verified': False,
            'is_active': True
        }
        
        user_payload = {
            'user_device_token': payload.get("user_device_token"),
            'platform_type': payload.get("platform_type"),
            'device_type': payload.get("device_type"),
            'access_token': payload.get("access_token"),
            'is_welcome_message_sent': False
        }
        user_payload.update(extra_secret_data)
        
        print('extra_secret_data: ', extra_secret_data) 
        
        if not record:
            
            vault_manager_object = VaultServiceManager()
            
            if payload.get("is_social_login"):
                user_payload['is_verified'] = extra_secret_data['is_verified'] = True
                new_user_id = str(create_user(user_payload))
                
                parsed_date = datetime.fromisoformat(str(timezone.now()))
                date_of_join = parsed_date.strftime("%B %d, %Y")

                user_profiles_payload = {
                    'user_id': new_user_id,
                    'full_name': None,
                    'username': None,
                    'gender': None,
                    'date_of_birth': None,
                    'birth_time': None,
                    'birth_place': None,
                    'latitude': None,
                    'longitude': None,
                    'mobile_number': payload.get("mobile_number"),
                    'email': payload.get("email"),
                    'default_language': default_language,
                    'date_of_join': date_of_join,
                    'is_active': True
                }
                
                new_user_profile_id = str(create_user_profile(user_profiles_payload))
                print('new_user_profile_id: ', new_user_profile_id)
                
                registration_required = False
                target_cred = new_user_id
                extra_secret_data['target_cred'] = target_cred
                
                success, token_hash, token_secret_path, expiry = vault_manager_object.save_token_to_vault(pretoken=None, user_id=new_user_id, raw_password=None, admin=admin_flag, **extra_secret_data)
                print('success, token_hash, token_secret_path, expiry : ', success, token_hash, token_secret_path, expiry )
                
                jwt_type = "2f"
                prepare_jwt_data = prepare_jwt_data_handler(
                    token_hash=token_hash,
                    token_secret_path=token_secret_path,
                    expiry=expiry,
                    jwt_type=jwt_type,
                    registration_required=registration_required,
                    idx=target_cred
                )
            else:
                user_id = target_cred
                success, token_hash, token_secret_path, expiry = vault_manager_object.save_token_to_vault(pretoken=None, user_id=user_id, raw_password=None, admin=admin_flag, **extra_secret_data)
                print('success, token_hash, token_secret_path, expiry : ', success, token_hash, token_secret_path, expiry )
                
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
                
                if login_type == "email":
                    success, message = send_otp_over_mail(token_hash=token_hash, email_address=target_cred, language=default_language)
                elif login_type == "mobile":
                    success, message = send_otp_over_sms(token_hash=token_hash, mobile_number=target_cred, language=default_language)
                
        else:
            user_id = str(record["_id"])
            
            projection = {"default_language": 1}
            
            user_profile = fetch_user_profile(user_id=user_id, projection=projection)
            print('user_profile: ', user_profile)
            
            default_language = user_profile.get("default_language")
            
            print('xxxxxxxxxxxxxxxxxxxxx user_id: ', user_id)
            registration_required = False
            login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes = authenticate(user_id=user_id, raw_password=None, admin=admin_flag)
            print('login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes, message: ', login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes)
            
            if login_success and success and not user_blocked:
                
                if not payload.get("is_social_login") and payload.get("login_type") == "email":
                    success, message = send_otp_over_mail(token_hash=token_hash, email_address=target_cred, language=default_language)
                    print('\n\n\n user login success, message: ', success, message)
                    
                if payload.get("is_social_login"):
                    jwt_type = "2f"
                    target_cred = user_id
                    prepare_jwt_data = prepare_jwt_data_handler(
                        token_hash=token_hash,
                        token_secret_path=token_secret_path,
                        expiry=expiry,
                        jwt_type=jwt_type,
                        registration_required=registration_required,
                        idx=target_cred
                    )
                else:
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
                    
        if not user_blocked:
            final_jwt_token = create_jwt_token(prepare_jwt_data)
            
            # set httpOnly session cookie.
            response = CookieService.create_session_cookie(response=response, key="session-id", value=final_jwt_token, expiry=token_expiry)
            
            if payload.get("is_social_login"):
                # message = _("User verified through social login.")
                message = language_config.get('login_successful_message')
            else:
                #  message = _("OTP has been sent successfully to {}").format(
                #     f"'{mask_email(target_cred)}' email id" if payload.get("login_type") == "email" else
                #         _(f"'{mask_mobile(target_cred)}' mobile number.")
                # )
                 
                message = language_config.get('otp_email_sent_success_message').format(mask_email(target_cred)) if payload.get("login_type") == "email" else language_config.get('otp_mobile_sent_success_message').format(mask_mobile(target_cred))

            print('message: ', message)
            
            response_data = {
                "otp_block_status": user_blocked,
                'otp_timer_duration_seconds': Constants.OTP_TIMER_DURATION_SECONDS,
                'token': final_jwt_token,
                'expiry': token_expiry,
                "registration_required": registration_required,
            }
            
            response = ApiResponse.success(response=response, data=response_data, message=message)

            required_to_sent_welcome_message = False if record and record.get('is_welcome_message_sent') else True
            
            if required_to_sent_welcome_message and payload.get("is_social_login") and payload.get("email"):
                recipient_email = record.get('email') if record else target_cred
                pretty_print(recipient_email)
                
                if record:
                    user_id = record.get('user_id')
                    recipient_email = record.get('email')
                else:
                    user_id = target_cred
                    recipient_email = payload.get("email")
                
                is_success, message = send_welcome_mail(recipient_email=recipient_email, username='user', language=default_language)

                if is_success:
                    document = update_user(user_id, payload={'is_welcome_message_sent': True})
                    pretty_print(document)
            
        if not success and user_blocked and (remaining_hour > 0 or remaining_minutes > 0):

            response_data = {
                'otp_block_status': user_blocked,
                'otp_block_error_message': language_config.get('otp_block_error_message').format(remaining_hour, remaining_minutes)
            }
            
            response = ApiResponse.user_blocked(response=response, data=response_data, message=language_config.get('user_blocked_message'))

        return response
    
    
class ResendOTPView(APIView):
    authentication_classes = [OneFactorAuthentication]
    permission_classes = [UserPermission]
    serializer_class = None

    @extend_schema(
        tags=["Authentication APIs"],
        description='Resend OTP API',
        summary="Resend OTP API",
    )
    def post(self, request, **kwargs):
        response = Response()

        token = extract_token(request)
        prepare_jwt_data = extract_jwt_payload(token)
        pretty_print('prepare_jwt_data: ', prepare_jwt_data)
        
        extracted_payload = prepare_jwt_data["payload"]
        extracted_payload = base64_to_dict(extracted_payload)
        default_language = extracted_payload.get('default_language', 'en')
        
        pretty_print(extracted_payload)
        record = check_user_exists(extracted_payload.get("email"), extracted_payload.get("mobile_number"))
        pretty_print('record: ', record)
        
        if not record:
            user_id = extracted_payload.get("email") or extracted_payload.get("mobile_number") 
        else:
            user_id = str(record["_id"])
            
            projection = {"default_language": 1}
            
            user_profile = fetch_user_profile(user_id=user_id, projection=projection)
            print('user_profile: ', user_profile)
            
            default_language = user_profile.get("default_language")
        
        language_config = get_language_config(language=default_language)
            
        pretty_print('xxxxxxxxxxxxxxxxxxxxx user_id: ', user_id)
        login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes = authenticate(user_id=user_id, raw_password=None, admin=False)
        pretty_print('qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes: ', login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes)

        if login_success and success and not user_blocked:
            
            token_expiry = get_expiry_timestamp(expire_in_mins=10)
            pretty_print('pppppppppppppppppppppppppppppppppppppp')
            
            if extracted_payload.get("login_type") == "email":
                pretty_print('Sending email notification')
                send_otp_over_mail(token_hash, extracted_payload.get("email"), language=default_language)
                
            elif extracted_payload.get("login_type") == "mobile_number":
                pretty_print('Sending sms mobile notification')
                send_otp_over_sms(token_hash, extracted_payload.get("mobile_number"), language=default_language)
                
            pretty_print("Asddddwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwww")
            
            prepare_new_jwt_data = prepare_jwt_data_handler(
                token_hash=prepare_jwt_data["token_key"],
                token_secret_path=prepare_jwt_data["path"],
                expiry= token_expiry, #prepare_jwt_data["expiry"] + (60 * 10),
                jwt_type=prepare_jwt_data["type"],
                registration_required=prepare_jwt_data["registration_required"],
                idx=prepare_jwt_data["id"],
                payload=dict_to_base64(extracted_payload)
            )
            
            final_jwt_token = create_jwt_token(prepare_new_jwt_data)
            
            message = language_config.get('otp_email_sent_success_message').format(mask_email(extracted_payload.get("email"))) if extracted_payload.get("login_type") == "email" else language_config.get('otp_mobile_sent_success_message').format(mask_mobile(extracted_payload.get("mobile")))

            # # if payload.get("login_type") == "email":
            # message = "OTP has been sent successfully to {}".format(
            #     f"'{mask_email(extracted_payload.get("email"))}' email id" if extracted_payload.get("login_type") == "email" else
            #         f"'{mask_mobile(extracted_payload.get("mobile"))}' mobile number."
            # )
            # set httpOnly session cookie.
            response = CookieService.create_session_cookie(response=response, key="session-id", value=final_jwt_token, expiry=token_expiry)
            
            pretty_print("sadddddddddddddddddddddddddddddddddddd")
            
            # response.data = {
            #     'success': True,
            #     'token': final_jwt_token,
            #     'expiry': token_expiry, #prepare_jwt_data["expiry"] + (60 * 10),
            #     "registration_required": prepare_jwt_data["registration_required"],
            #     "otp_sent_to": prepare_jwt_data["id"],
            #     "message": "",
            #     "id": prepare_jwt_data["id"]
            # }

            response_data = {
                "otp_block_status": user_blocked,
                'otp_timer_duration_seconds': Constants.OTP_TIMER_DURATION_SECONDS,
                'token': final_jwt_token,
                'expiry': token_expiry,
                "registration_required": prepare_jwt_data["registration_required"],
                # "otp_sent_to": target_cred if not payload.get("is_social_login") else None,
                # "id": target_cred
            }
            
            response = ApiResponse.success(response=response, data=response_data, message=message)
        
        if not success and user_blocked and (remaining_hour > 0 or remaining_minutes > 0):

            response_data = {
                'otp_block_status': user_blocked,
                'otp_block_error_message': language_config.get('otp_block_error_message').format(remaining_hour, remaining_minutes)
            }
            
            response = ApiResponse.user_blocked(response=response, data=response_data)

        return response
    
    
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
                data["body"]["otp_error_message"] = message
                
            if token:
                data["body"]["auth_token"] = token
                
            return True, data,
        except Exception as e:
            print('e: ', e)
            # self.traceback_print(e)
            return False, str(e),

    def get_target_credentials(self, payload):
        if payload.get("login_type") == "email":
            return payload.get("email")
        
        elif payload.get("login_type") == "mobile_number":
            return payload.get("country_code") + payload.get("mobile_number")
        
        else:
            if payload.get("email"):
                return payload.get("email")
            
            if payload.get("mobile_number"):
                return payload.get("country_code") + payload.get("mobile_number")
            
            if payload.get("username"):
                return payload.get("username")

    @extend_schema(
        tags=["Authentication APIs"],
        description='Verify OTP API',
        summary="Verify OTP API",
    )
    def post(self, request, **kwargs):
        response = Response()

        token = extract_token(request)
        prepare_jwt_data = extract_jwt_payload(token)
        print('prepare_jwt_data: ', prepare_jwt_data)

        payload = request.data
        otp = payload.get("otp")
        target_cred = prepare_jwt_data["id"]
        token_hash = prepare_jwt_data["token_key"]
        
        print('target_cred: ', target_cred)
        user_block_status = False
        message = None
        final_jwt_token = None
        
        extracted_payload = prepare_jwt_data["payload"]
        extracted_payload = base64_to_dict(extracted_payload)
        print('extracted_payload: ', extracted_payload)
        
        default_language = extracted_payload.get("default_language")
        
        record = check_user_exists(extracted_payload.get("email"), extracted_payload.get("mobile_number"))
        
        if record:      
            user_id = str(record["_id"])
            projection = {"default_language": 1}
            
            user_profile = fetch_user_profile(user_id=user_id, projection=projection)
            print('user_profile: ', user_profile)
            
            default_language = user_profile.get("default_language")
            
        language_config = get_language_config(language=default_language)
        pretty_print(language_config)

        vault_manager_object = VaultServiceManager()

        login_success, success, token_hash, token_secret_path, otp_counter, expiry, user_email, message, user_blocked, remaining_hour, remaining_minutes = vault_manager_object.authenticate_otp(otp=otp, token_hash=token_hash)
        print('post : login_success, success, token_hash, token_secret_path, otp_counter, expiry, user_email, message, user_blocked, remaining_hour, remaining_minutes: ', login_success, success, token_hash, token_secret_path, otp_counter, expiry, user_email, message, user_blocked, remaining_hour, remaining_minutes)
        
        if not login_success and otp_counter > 0:

            if otp_counter == 1:
                message = language_config.get('otp_failed_one_time_message')
            elif otp_counter in [2, 3]:
                message =  language_config.get('otp_failed_two_three_time_message').format(otp_counter, Constants.OTP_MAX_TRIES)
            elif otp_counter == 4:
                message = language_config.get('otp_failed_four_time_message').format(otp_counter, Constants.OTP_MAX_TRIES)
            else:  # ATTEMPT 5
                user_block_status = True
                message = language_config.get('otp_block_error_message').format(remaining_hour, remaining_minutes)
        
        elif login_success and success:
            
            user_payload = {
                'user_device_token': extracted_payload.get("user_device_token"),
                'platform_type': extracted_payload.get("platform_type"),
                'device_type': extracted_payload.get("device_type"),
                'access_token': extracted_payload.get("access_token"),
                'social_user_id': None,
                'is_welcome_message_sent': False,
                'is_active': True
            }
            user_payload.update(extracted_payload)
            
            print('record: ', record)
            if not record:
                user_payload['is_verified'] = extracted_payload['is_verified'] = True
                new_user_id = str(create_user(user_payload))
                print('xxxxxxxxx new_user_id: ', new_user_id)
                
                parsed_date = datetime.fromisoformat(str(timezone.now()))
                date_of_join = parsed_date.strftime("%B %d, %Y")
                
                user_profiles_payload = {
                    'user_id': new_user_id,
                    'full_name': None,
                    'username': None,
                    'gender': None,
                    'date_of_birth': None,
                    'birth_time': None,
                    'birth_place': None,
                    'latitude': None,
                    'longitude': None,
                    'mobile_number': extracted_payload.get("mobile_number"),
                    'email': extracted_payload.get("email"),
                    'default_language': default_language,
                    'date_of_join': date_of_join,
                    'is_active': True
                }
                
                new_user_profile_id = str(create_user_profile(user_profiles_payload))
                print('new_user_profile_id: ', new_user_profile_id)
                
                token_secret_path, user_cred_secret_path = vault_manager_object.get_token_and_secret_paths(token_hash, user_email, False)
                print('XXXXXXXXXXXX  token_secret_path, user_cred_secret_path : ',  token_secret_path, user_cred_secret_path )
                
                vault_manager_object.delete_old_token(token_secret_path)
                vault_manager_object.delete_old_token(user_cred_secret_path)
                
                print('extracted_payload: ', extracted_payload)
                extra_secret_data = extracted_payload.copy()
                
                print('``````````````````````````` extra_secret_data: ', extra_secret_data)
                
                vault_manager_object.save_token_to_vault(user_id=new_user_id, **extra_secret_data)
                
            else:
                new_user_id = str(record["_id"])
                
            target_cred = new_user_id
            jwt_type = "2f"
            prepare_new_jwt_data = prepare_jwt_data_handler(
                token_hash=token_hash,
                token_secret_path=token_secret_path,
                expiry=expiry,
                jwt_type=jwt_type,
                registration_required=False,
                idx=target_cred
            )

            final_jwt_token = create_jwt_token(prepare_new_jwt_data)

            response = CookieService.create_session_cookie(response=response, key="session-id", value=final_jwt_token, expiry=expiry)

            # Save device token to send notification
            if payload.get("user_device_token"):
                save_or_get_user_device_token(payload.get("user_device_token"), target_cred, "user", extracted_payload.get("platform_type"),  extracted_payload.get("device_type"))

            required_to_sent_welcome_message = False if record and record.get('is_welcome_message_sent') else True
            
            if required_to_sent_welcome_message and not extracted_payload.get("is_social_login") and extracted_payload.get('login_type') == 'email' and extracted_payload.get("email"):
                
                if record:
                    user_id = str(record.get('_id'))
                    recipient_email = record.get('email')
                else:
                    user_id = target_cred
                    recipient_email = extracted_payload.get("email")
                
                is_success, _ = send_welcome_mail(recipient_email=recipient_email, username='user', language=default_language)
                print('is_success, message: ', is_success, _)
                
                print('user_id: ', user_id)
                if is_success:
                    document = update_user(user_id, payload={'is_welcome_message_sent': True})
                    pretty_print(document)
                    
        if message == 'OTP is expired':
            login_success, expiry, final_jwt_token = False, None, None
        
        response_data = {
            "id": target_cred,
            "otp_block_status": user_block_status,
            "otp_counter": otp_counter,
            "otp_max_tries": Constants.OTP_MAX_TRIES,
        }
        
        print('message: ', message)
        if login_success and success and final_jwt_token:
            print('IF.............................................')
            
            response_data["auth_token"] = final_jwt_token
            response_data['expiry'] = expiry
            response_data["registration_required"] = False
            if not message:
                message = language_config.get('login_successful_message')
            response = ApiResponse.success(response=response, data=response_data, message=message)
        else:
            print('ELSE.............................................')
            response_data["otp_error_message"] = message
            print('response_data: ', response_data)
            message = language_config.get('otp_verification_failed_message')
            print('message: ', message)
            response = ApiResponse.auth_failed(response=response, data=response_data, message=message)
            
        
        return response
    

class UserProfileRetrieveUpdateView(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.UpdateUserProfileSerializer
    
    @extend_schema(
        tags=["User Profile"],
        description='Retrieve user profile information.',
        summary="Get User Profile",
        parameters=[serializers.UserLanguageInputSerializer]
    )
    def get(self, request, *arg, **kwargs):
        response = Response()
        
        token = extract_token(request=request)
        extracted_payload = extract_jwt_payload(token=token)
        print('extracted_payload: ', extracted_payload)
        
        user_id = request.user.get('id')
        print('user_id: ', user_id)
        
        if not ValidationHelper.validate_object_id(object_id=user_id):
            return ApiResponse.error(response, data={"error": f"Invalid user ID : {user_id}"}, message="Invalid user ID")

        profile = fetch_user_profile(user_id=user_id, remove_unnecessary_fields=True)

        if not profile:
            return ApiResponse.not_found(response=response, data={"error": f"User profile not found for user ID : {user_id}"}, message="User profile not found")
        
        return ApiResponse.success(response=response, data=profile)

    @extend_schema(
        tags=["User Profile"],
        description='Update user profile information.',
        summary="Update User Profile",
    )
    def patch(self, request):
        response = Response()
        
        user_id = request.user.get('id')
        
        if not user_id:
            return ApiResponse.auth_failed(response, data={"error": "You are not authorized to perform this operation."}, message="Permission denied.")

        update_data = request.data
        
        if update_data.get('email'):
            update_data.pop('email')
            
        mongodb_service_manager_object = MongoDBServiceManager()
        user_profiles_collection = MongoDBDocuments.USER_PROFILE_COLLECTION
        
        result = mongodb_service_manager_object.update_document(
            collection_name=user_profiles_collection, 
            query={"user_id": str(user_id)}, 
            update_data=update_data
        )
        # upsert=True

        if not result:
            return ApiResponse.not_found(response=response, data={"error": f"User profile not found for user ID : {user_id}"}, message="User profile not found")
        
        profile = fetch_user_profile(user_id=user_id, remove_unnecessary_fields=True)
        
        return ApiResponse.success(response=response, data=profile, message="Profile updated successfully")
    

class EmailUpdateView(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.EmailUpdateSerializer
    
    @extend_schema(
        tags=["Authentication APIs"],
        description='',
        summary='',
    )
    def post(self, request):
        response = Response()
        
        user_id = request.user.get('id', None)
    
        if not user_id:
            return ApiResponse.auth_failed(response, data={"error": "You are not authorized to perform this operation."}, message="Permission denied.")

        user_email = request.data.get('email', None)
        
        if not user_email:
            return ApiResponse.error(response=response, data={"error": "Email is required"}, message="Email is required")
        
        if not ValidationHelper.validate_email(email=user_email):
            return ApiResponse.error(response=response, data={"error": f"Invalid email : {user_email}"}, message="Invalid email")
        
        token = extract_token(request=request)
        extracted_payload = extract_jwt_payload(token=token)
        print('extracted_payload: ', extracted_payload)
        
        token_hash = extracted_payload.get('token_key')
        print('token_hash: ', token_hash)
        
        projection = {"default_language": 1}
        
        user_profile = fetch_user_profile(user_id=user_id, projection=projection)
        print('user_profile: ', user_profile)
        
        default_language = user_profile.get("default_language")
        
        language_config = get_language_config(language=default_language)
        pretty_print(language_config)
    
        status = send_verification_otp_mail(recipient_email=user_email, token_hash=token_hash, language=default_language)
        print('status: ', status)

        if not status:
            return ApiResponse.not_found(response=response, data={"error": "User profile not found."}, message="User profile not found")
        
        input_dict = {'email': user_email, 'iat': int(datetime.now().timestamp()), 'expiry': get_expiry_timestamp(expire_in_mins=5)}
        print('input_dict: ', input_dict)
        
        otp_token = dict_to_base64(input_dict=input_dict)
        print('otp_token: ', otp_token)
        
        message = language_config.get('verification_mail_sent_successfully_message')
        
        return ApiResponse.success(response=response, data={'otp_token': otp_token}, message=message)
    

class VerifyEmailOTPView(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.VerifyEmailOTPSerializer

    @extend_schema(
        tags=["Authentication APIs"],
        description='Verify OTP for email update.',
        summary="Verify Email OTP",
    )
    def post(self, request):
        response = Response()
        error_msg = 'Invalid OTP'
        user_input = request.data
        
        token = extract_token(request=request)
        extracted_payload = extract_jwt_payload(token=token)
        print('extracted_payload: ', extracted_payload)
        
        user_id = request.user.get('id')
        print('user_id: ', user_id)
        
        if not user_id:
            return ApiResponse.auth_failed(response, data={"error": "You are not authorized to perform this operation."}, message="Permission denied.")

        missing_required_field = ValidationHelper.validate_required_fields(user_input=user_input, required_fields=['otp', 'otp_token'])
        
        if missing_required_field:
            return ApiResponse.error(response, data={"error": f"Missing required field : {missing_required_field}"}, message="Missing required field")
        
        email_otp = request.data.get('otp', None)
        otp_token = request.data.get('otp_token', None)
        
        if not email_otp:
            return ApiResponse.error(response, data={"error": error_msg}, message=error_msg)
        
        if not otp_token:
            return ApiResponse.error(response, data={"error": error_msg}, message=error_msg)
        
        user_data = base64_to_dict(base64_str=otp_token)
        
        expiry = user_data.get('expiry', None)
        iat = user_data.get('iat', None)
        
        if not expiry:
            return ApiResponse.error(response, data={"error": error_msg}, message=error_msg)
        
        email = user_data.get('email', None)
        
        if not ValidationHelper.validate_email(email=email):
            return ApiResponse.error(response=response, data={"error": f"Invalid email : {email}"}, message="Invalid email")

        current_timestamp = int(round(timezone.now().timestamp()))
        if current_timestamp > expiry and (current_timestamp - iat)  > 300:  # OTP valid for 5 minutes
            return ApiResponse.error(response, data={"error": "Entered OTP is expired"}, message="OTP is expired")

        token = extract_token(request=request)
        extracted_payload = extract_jwt_payload(token=token)
        print('extracted_payload: ', extracted_payload)
        
        token_hash = extracted_payload.get('token_key')
        print('token_hash: ', token_hash)
        
        projection = {"default_language": 1}
        
        user_profile = fetch_user_profile(user_id=user_id, projection=projection)
        print('user_profile: ', user_profile)
        
        default_language = user_profile.get("default_language")
        
        language_config = get_language_config(language=default_language)
        pretty_print(language_config)
        
        vault_manager_object = VaultServiceManager()

        login_success, success, token_hash, token_secret_path, otp_counter, expiry, user_email, message, user_blocked, remaining_hour, remaining_minutes = vault_manager_object.authenticate_otp(otp=email_otp, token_hash=token_hash)
        print('post : login_success, success, token_hash, token_secret_path, otp_counter, expiry, user_email, message, user_blocked, remaining_hour, remaining_minutes: ', login_success, success, token_hash, token_secret_path, otp_counter, expiry, user_email, message, user_blocked, remaining_hour, remaining_minutes)
        
        if login_success and success:
            
            # Update the user's email in the database
            mongodb_service_manager_object = MongoDBServiceManager()
            user_profiles_collection = MongoDBDocuments.USER_PROFILE_COLLECTION
            result = mongodb_service_manager_object.update_document(
                collection_name=user_profiles_collection,
                query={"user_id": user_id},
                update_data={"email": email}
            )

            if not result:
                return ApiResponse.not_found(response=response, data={"error": f"User profile not found for user ID : {user_id}"}, message="User profile not found")
        
            profile = fetch_user_profile(user_id=user_id, remove_unnecessary_fields=True)
            
            message = language_config.get('email_updated_successfully_message')
            
            return ApiResponse.success(response=response, data=profile, message=message)
        else:
            return ApiResponse.error(response=response, data={'error': 'Invalid OTP entered.'}, message="Invalid OTP.")


        