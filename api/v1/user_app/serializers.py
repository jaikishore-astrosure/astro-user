from rest_framework import serializers
from common.utils import DEVICE_TYPE_CHOICE_LIST, LANGUAGE_CODE_CHOICE_LIST, LOGIN_TYPE_CHOICE_LIST


class UserLanguageInputSerializer(serializers.Serializer):
    language = serializers.ChoiceField(choices=LANGUAGE_CODE_CHOICE_LIST, default="en")

class CommonResponseSerializer(serializers.Serializer):
    status_code = serializers.IntegerField(help_text="The status code of the response")
    success = serializers.BooleanField(help_text="Indicates if the request was successful")
    message = serializers.CharField(help_text="A message providing additional information about the response")
    body = serializers.JSONField(default=dict, help_text="The detailed body of the response")


class UserDeviceInformationSerializer(serializers.Serializer):
    user_device_token = serializers.CharField(required=False)
    platform_type = serializers.CharField(required=False)
    device_type = serializers.ChoiceField(required=True, choices=DEVICE_TYPE_CHOICE_LIST)
    ip_address = serializers.CharField(required=True)
    default_language = serializers.ChoiceField(choices=LANGUAGE_CODE_CHOICE_LIST, default="en")

class UserLoginSerializer(UserDeviceInformationSerializer):
    email = serializers.EmailField(required=False)
    is_social_login = serializers.BooleanField(required=True)
    login_type = serializers.ChoiceField(required=True, choices=LOGIN_TYPE_CHOICE_LIST)
    country_code = serializers.CharField(default="+91")
    mobile_number = serializers.CharField(required=False)
    user_type = serializers.CharField(default="customer")
    access_token = serializers.CharField(required=False)


class UserOTPSerializer(serializers.Serializer):
    user_device_token = serializers.CharField(required=True)
    otp = serializers.CharField(required=True)
    
    
class UpdateUserProfileSerializer(serializers.Serializer):
    full_name = serializers.CharField(required=False)
    username = serializers.CharField(required=False)
    gender = serializers.CharField(required=False)
    date_of_birth = serializers.CharField(required=False)
    birth_time = serializers.CharField(required=False)
    latitude = serializers.CharField(required=False)
    longitude = serializers.CharField(required=False)
    mobile_number = serializers.CharField(required=False)
    email = serializers.CharField(required=False)
    default_language = serializers.CharField(required=False)

    
    # {
    #     "status_code": 200,
    #     "success": true,
    #     "message": "Request was successful",
    #     "body": {
    #         "user_id": "6673bf731477fb9482cb00be",
    #         "full_name": null,
    #         "username": null,
    #         "gender": null,
    #         "date_of_birth": null,
    #         "birth_time": null,
    #         "birth_place": null,
    #         "latitude": null,
    #         "longitude": null,
    #         "birth_timezone": null,
    #         "location": {},
    #         "mobile_number": null,
    #         "email": "ankit-astro-001@yopmail.com",
    #         "default_language": "en",
    #         "default_astrology": "western",
    #         "date_of_join": "June 20, 2024",
    #         "is_primary_profile": true,
    #         "is_active": true,
    #         "created_at": "2024-06-20T05:34:45.021000",
    #         "updated_at": "2024-06-20T05:34:45.021000",
    #         "profile_id": "6673bf751477fb9482cb00c0"
    #     }
    # }


class ResponseGetUserProfileSerializer(CommonResponseSerializer):
    body = serializers.ListSerializer(
        child=UpdateUserProfileSerializer(),
        help_text="A list of languages with their codes and names"
    )
    
class EmailUpdateSerializer(serializers.Serializer):
    email = serializers.CharField(required=True)
    

class VerifyEmailOTPSerializer(serializers.Serializer):
    otp = serializers.CharField(required=True)
    otp_token = serializers.CharField(required=True)
    

