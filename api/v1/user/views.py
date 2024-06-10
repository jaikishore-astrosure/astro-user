from datetime import datetime
from django.utils import timezone
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.status import (HTTP_200_OK, HTTP_201_CREATED,
                                   HTTP_400_BAD_REQUEST, HTTP_401_UNAUTHORIZED,
                                   HTTP_403_FORBIDDEN, HTTP_404_NOT_FOUND,
                                   HTTP_423_LOCKED)

from api.v1.user import serializers
from api.v1.user.utils import (prepare_jwt_data_handler, create_jwt_token,
                               extract_token, extract_jwt_payload,
                               dict_to_base64, base64_to_dict,
                               authenticate, send_otp_over_mail, send_otp_over_sms)

from api.v1.user.mongo_utils import (save_or_get_user_device_token, 
                                     check_user_exists, create_user, create_user_profile, fetch_user_profile)

from common.services import (VaultServiceManager, MongoDBServiceManager, SocialLoginServiceManager)

from common import (CustomTokenAuthentication, OneFactorAuthentication, 
                    GuestAuthentication, QueryParamTokenAuthenticator, 
                    AnonymousPermission, UserPermission, ValidationHelper)

from config import Constants, MongoDBDocuments
from common.utils import (get_traceback_str, get_custom_utc_datetime, 
                          get_expiry_timestamp, mask_email, mask_mobile, ApiResponse, CookieService)

from bson import ObjectId
import re
import time

import logging
logger = logging.getLogger(__name__)

# Create your views here.


class UserLoginView(APIView):
    authentication_classes = [] #GuestAuthentication
    permission_classes = [] #AnonymousPermission
    serializer_class = serializers.UserLoginSerializer

        
    # def validate_pattern(self, data_string, data_type):
    #     if data_type == "mobile":
    #         # Mobile number validation for Saudi Arabian numbers without ISD code
    #         mobile_pattern = r'^[\d]+$'
    #         if re.match(mobile_pattern, data_string):
    #             return True
    #         else:
    #             return False
    #     elif data_type == "email":
    #         # General email validation
    #         email_pattern = r'^[\w\.-]+@[\w\.-]+$'
    #         if re.match(email_pattern, data_string):
    #             return True
    #         else:
    #             return False
    #     else:
    #         # Handle unsupported data types
    #         return False
    
    def fetch_required_fields(self, payload):
        # Determine required fields based on is_social_login and login_type
        required_fields = []
        if payload.get("is_social_login"):
            required_fields = [
                "user_device_token", "platform_type", "device_type", 
                "language", "is_social_login", "login_type", "access_token"
            ]
        else:
            login_type = payload.get("login_type")
            if login_type:
                if login_type == "email":
                    required_fields = [
                        "platform_type", "device_type", "language", 
                        "email"
                    ]
                elif login_type == "mobile_number":
                    required_fields = [
                        "platform_type", "device_type", "language", 
                        "country_code", 
                        "mobile_number"
                    ]
                else:
                    required_fields = [
                        "email or mobile_number"
                    ]
            else:
                required_fields = [
                    "platform_type", "device_type", "language", 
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
                errors={'missing_fields': missing_fields}, 
                message="Missing required fields"
            )
        
        # user_email_id = payload["email"]
        login_type = payload.get("login_type")
        
        language = payload.get("language")
        
        if not ValidationHelper.validate_language(language):
            return Response({
                    'success': False,
                    'message': "Unsupported language"
                }, status=HTTP_400_BAD_REQUEST)
        
        admin_flag = payload.get("user_type") == "admin"

        if payload.get("login_type") == "mobile_number" and payload.get("mobile_number") and not ValidationHelper.validate_mobile_number(payload.get("mobile_number")):
            return Response({
                'success': False,
                'message': "Invalid Mobile No."
            }, status=HTTP_400_BAD_REQUEST)
    
        if payload.get("login_type") == "email" and payload.get("email") and not ValidationHelper.validate_email(payload.get("email")):
            return Response({
                'success': False,
                'message': "Invalid Email ID"
            }, status=HTTP_400_BAD_REQUEST)

        registration_required = True
        target_cred = self.get_target_credentials(payload)
        
        user_email = payload.get("email")
        mobile_number = payload.get("mobile_number")
        
        print('target_cred: ', target_cred)
        # raw_password = payload.get("password", None)

        if payload.get("is_social_login"):
            provider = payload.get("login_type")
            access_token = payload.get("access_token")
            
            social_login_result = SocialLoginServiceManager.verify_token(provider, access_token)
            print('social_login_result: ', social_login_result)
            
            if social_login_result.get("success"):
                
                _id = str(social_login_result.get("data").get("id", None))
                user_email = social_login_result.get("data").get("email", None)
                mobile_number = social_login_result.get("data").get("mobile_number", None)
                first_name = social_login_result.get("data").get("first_name", None)
                last_name = social_login_result.get("data").get("last_name", None)
                
                payload['social_login_id'] = _id
                payload['email'] = user_email
                payload['mobile_number'] = mobile_number
                
                target_cred = user_email or mobile_number
                
        record = check_user_exists(user_email, mobile_number)

        print('record: ', record)
        
        prepare_jwt_data = None
        token_hash = None
        user_blocked = False
        
        print('payload: ', payload)
        
        token_expiry = get_expiry_timestamp(expire_in_mins=10)
        
        extra_secret_data = {
            'target_cred': target_cred,
            'is_social_login': payload.get("is_social_login"),
            'login_type': payload.get("login_type"),
            'social_login_id': payload.get("social_login_id"),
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
                    'language': payload.get("language"),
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
                    success, message = send_otp_over_mail(token_hash=token_hash, email_address=target_cred)
                elif login_type == "mobile":
                    success, message = send_otp_over_sms(token_hash=token_hash, mobile_number=target_cred)
                
        else:
            user_id = str(record["_id"])
            print('xxxxxxxxxxxxxxxxxxxxx user_id: ', user_id)
            registration_required = False
            login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes = authenticate(user_id=user_id, raw_password=None, admin=admin_flag)
            print('login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes, message: ', login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes)
            
            if login_success and success and not user_blocked:
                
                if not payload.get("is_social_login") and payload.get("login_type") == "email":
                    success, message = send_otp_over_mail(token_hash=token_hash, email_address=target_cred)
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
            
            # if payload.get("login_type") == "email":
            message = "OTP has been sent successfully to {}".format(
                f"'{mask_email(target_cred)}' email id" if payload.get("login_type") == "email" else
                    f"'{mask_mobile(target_cred)}' mobile number."
            )

            # elif payload.get("login_type") == "mobile_number":
            #     message = f"OTP has been sent successfully to '{mask_mobile(target_cred)}' mobile number."
                
            print('message: ', message)
            
            response_data = {
                "otp_block_status": user_blocked,
                'otp_timer_duration_seconds': Constants.OTP_TIMER_DURATION_SECONDS,
                'token': final_jwt_token,
                'expiry': token_expiry,
                "registration_required": registration_required,
                # "otp_sent_to": target_cred if not payload.get("is_social_login") else None,
                # "id": target_cred
            }
            
            response = ApiResponse.success(response=response, data=response_data, message=message)
            
        if not success and user_blocked and (remaining_hour > 0 or remaining_minutes > 0):
            
            if remaining_hour == 0 and remaining_minutes > 0:
                time_str = f"{remaining_minutes} mins"
            elif remaining_hour > 0 and remaining_minutes == 0:
                time_str = f"{remaining_hour} hr"
            else:
                time_str = f"{remaining_hour} hr, {remaining_minutes} mins"

            response_data = {
                'otp_block_status': user_blocked,
                'otp_block_error_message': Constants.OTP_BLOCK_ERROR_MESSAGE_VALUE.format(time_str)
            }
            
            response = ApiResponse.user_blocked(response=response, data=response_data)

        return response
    
    
class ResendOTPView(APIView):
    authentication_classes = [OneFactorAuthentication]
    permission_classes = [UserPermission]

    @extend_schema(
        tags=["Authentication APIs"],
        description='Resend OTP API',
        summary="Resend OTP API",
    )
    def post(self, request, **kwargs):
        response = Response()

        token = extract_token(request)
        prepare_jwt_data = extract_jwt_payload(token)
        print('prepare_jwt_data: ', prepare_jwt_data)
        
        extracted_payload = prepare_jwt_data["payload"]
        extracted_payload = base64_to_dict(extracted_payload)
        
        print('extracted_payload: ', extracted_payload)
        record = check_user_exists(extracted_payload.get("email"), extracted_payload.get("mobile_number"), extracted_payload.get("login_type"))
            
        user_id = str(record["_id"])
        print('xxxxxxxxxxxxxxxxxxxxx user_id: ', user_id)
        login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes = authenticate(user_id=user_id, raw_password=None, admin=False)
        print('qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqlogin_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes: ', login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes)

        if login_success and success and not user_blocked:
            
            token_expiry = get_expiry_timestamp(expire_in_mins=10)
            print('pppppppppppppppppppppppppppppppppppppp')
            if extracted_payload.get("login_type") == "email":
                send_otp_over_mail(token_hash, extracted_payload.get("email"))
                
            print("Asddddwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwww")
            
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

            # if payload.get("login_type") == "email":
            message = "OTP has been sent successfully to {}".format(
                f"'{mask_email(extracted_payload.get("email"))}' email id" if extracted_payload.get("login_type") == "email" else
                    f"'{mask_mobile(extracted_payload.get("mobile"))}' mobile number."
            )
            # set httpOnly session cookie.
            response = CookieService.create_session_cookie(response=response, key="session-id", value=final_jwt_token, expiry=token_expiry)
            
            print("sadddddddddddddddddddddddddddddddddddd")
            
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
            
            if remaining_hour == 0 and remaining_minutes > 0:
                time_str = f"{remaining_minutes} mins"
            elif remaining_hour > 0 and remaining_minutes == 0:
                time_str = f"{remaining_hour} hr"
            else:
                time_str = f"{remaining_hour} hr, {remaining_minutes} mins"

            response_data = {
                'otp_block_status': user_blocked,
                'otp_block_error_message': Constants.OTP_BLOCK_ERROR_MESSAGE_VALUE.format(time_str)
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
                "body": {
                    "id": target_cred,
                    "otp_block_status": user_block_status,
                    "otp_counter": otp_counter,
                    "otp_max_tries": Constants.OTP_MAX_TRIES,
                    "registration_required": False,
                    'expiry': expiry,
                }
            }
            
            if message:
                data["body"]["otp_error_message"] = message
                
            if token:
                data["body"]["auth_token"] = token
                
            data["status_code"] =  200 if login_success and success else 401
            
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
        
        vault_manager_object = VaultServiceManager()

        login_success, success, token_hash, token_secret_path, otp_counter, expiry, user_email, message = vault_manager_object.authenticate_otp(otp=otp, token_hash=token_hash)
        print('post : login_success, success, token_hash, token_secret_path, otp_counter, expiry, user_email, message: ', login_success, success, token_hash, token_secret_path, otp_counter, expiry, user_email, message)
        
        if not login_success and otp_counter > 0:
            if otp_counter == 1:
                message = Constants.OTP_FAILED_ONE
            elif otp_counter in [2, 3]:
                message = Constants.OTP_FAILED_TWO_THREE.format(otp_counter, Constants.OTP_MAX_TRIES)
            elif otp_counter == 4:
                message = Constants.OTP_FAILED_FOUR.format(otp_counter, Constants.OTP_MAX_TRIES)
            else:  # ATTEMPT 5
                user_block_status = True
                message = Constants.OTP_FAILED_BLOCKED.format(otp_counter, Constants.OTP_MAX_TRIES, Constants.USER_BLOCK_TIMER_DURATION_MINUTES)
        
        elif login_success and success:
            
            extracted_payload = prepare_jwt_data["payload"]
            extracted_payload = base64_to_dict(extracted_payload)
            print('extracted_payload: ', extracted_payload)
            
            record = check_user_exists(extracted_payload.get("email"), extracted_payload.get("mobile_number"))
            
            user_payload = {
                'user_device_token': extracted_payload.get("user_device_token"),
                'platform_type': extracted_payload.get("platform_type"),
                'device_type': extracted_payload.get("device_type"),
                'access_token': extracted_payload.get("access_token"),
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
                    'language': extracted_payload.get("language"),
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
                # extra_secret_data.pop('_id')
                # extra_secret_data.pop('created_at')
                # extra_secret_data.pop('updated_at')
                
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

            # # set httpOnly session cookie.
            # response.set_cookie(key="session-id", value=final_jwt_token,
            #     expires=datetime.datetime.fromtimestamp(int(prepare_jwt_data["expiry"])), path='/', domain='localhost',
            #     secure=False, httponly=True, samesite='lax'
            # )
            
            CookieService.create_session_cookie(response=response, key="session-id", value=final_jwt_token, expiry=expiry)

            # response.data = {
            #     'success': True,
            #     'token': final_jwt_token,
            #     'expiry': expiry,
            #     "registration_required": False,
            #     "otp_sent_to": None,
            #     "message": "",
            #     "id": target_cred,
            # }

            # Save device token to send notification
            if payload.get("user_device_token"):
                save_or_get_user_device_token(extracted_payload.get("user_device_token"), target_cred, "user", extracted_payload.get("platform_type"),  extracted_payload.get("device_type"), extracted_payload.get("language", "ar"))
        
        if message == 'OTP is expired':
            login_success, expiry, final_jwt_token = False, None, None
        
        success, response_data =  self._get_response_data(target_cred, login_success, success, otp_counter, user_block_status, expiry, message, final_jwt_token)
        print('response: ', response)
        
        response.data = response_data
        
        # if otp == "121212":
        #     extracted_payload = prepare_jwt_data["token_key"]
        #     extracted_payload = base64_to_dict(extracted_payload)
        #     new_user_id = str(create_user(extracted_payload))
        #     success, token_hash, token_secret_path, expiry = vault_manager_object.save_token_to_vault(pretoken=None, user_id=new_user_id, raw_password=None, admin=False)
        #     if success:
        #         target_cred = new_user_id
        #         jwt_type = "2f"
        #         prepare_new_jwt_data = prepare_jwt_data_handler(
        #             token_hash=token_hash,
        #             token_secret_path=token_secret_path,
        #             expiry=expiry,
        #             jwt_type=jwt_type,
        #             registration_required=False,
        #             idx=target_cred
        #         )

        #         final_jwt_token = create_jwt_token(prepare_new_jwt_data)

        #         # set httpOnly session cookie.
        #         response.set_cookie(key="session-id", value=final_jwt_token,
        #             expires=datetime.datetime.fromtimestamp(int(prepare_jwt_data["expiry"])), path='/', domain='localhost',
        #             secure=False, httponly=True, samesite='lax'
        #         )

        #         response.data = {
        #             'success': True,
        #             'token': final_jwt_token,
        #             'expiry': expiry,
        #             "registration_required": False,
        #             "otp_sent_to": None,
        #             "message": "",
        #             "id": target_cred,
        #         }

        #         # Save device token to send notification
        #         if payload.get("user_device_token"):
        #             save_or_get_user_device_token(payload.get("user_device_token"), target_cred, "user", payload.get("platform_type"),  payload.get("device_type"), payload.get("language", "ar"))

        # else:
        #     response.data = {
        #         'success': False,
        #         'token': None,
        #         'expiry': None,
        #         "registration_required": False,
        #         "otp_sent_to": None,
        #         "message": "Invalid OTP",
        #         "id": target_cred,
        #     }

        #     response.status_code = 400

        return response
    

class UserProfileRetrieveUpdateView(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.UpdateUserProfileSerializer
    
    @extend_schema(
        tags=["User Profile"],
        description='Retrieve user profile information.',
        summary="Get User Profile",
    )
    def get(self, request, user_id):
        response = Response()
        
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
        responses={ 
            200: {
                "status_code": 200,
                "success": True,
                "message": "Profile updated successfully",
                "body": {
                    "user_id": "6666bad8268260790ab076fd",
                    "full_name": "Ankit Vaghani",
                    "gender": None,
                    "date_of_birth": None,
                    "birth_time": None,
                    "birth_place": None,
                    "latitude": None,
                    "longitude": None,
                    "mobile_number": None,
                    "email": "astrokurelogin@keuro.life",
                    "language": "en",
                    "date_of_join": "June 10, 2024",
                    "is_active": True,
                    "extra_field": "Not required"
                }
            }
        }
    )
    def patch(self, request, user_id):
        response = Response()
        
        if not ValidationHelper.validate_object_id(object_id=user_id):
            return ApiResponse.error(response, data={"error": f"Invalid user ID : {user_id}"}, message="Invalid user ID")

        update_data = request.data
        print('update_data: ', update_data)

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
    


        