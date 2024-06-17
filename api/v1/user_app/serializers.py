from rest_framework import serializers
from common.utils import DEVICE_TYPE_CHOICE_LIST, LANGUAGE_CODE_CHOICE_LIST, LOGIN_TYPE_CHOICE_LIST


class UserLanguageInputSerializer(serializers.Serializer):
    language = serializers.ChoiceField(choices=LANGUAGE_CODE_CHOICE_LIST, default="en")


class UserDeviceInformationSerializer(serializers.Serializer):
    user_device_token = serializers.CharField(required=False)
    platform_type = serializers.CharField(required=False)
    device_type = serializers.ChoiceField(required=True, choices=DEVICE_TYPE_CHOICE_LIST)
    language = serializers.ChoiceField(required=True, choices=LANGUAGE_CODE_CHOICE_LIST)


class UserLoginSerializer(UserDeviceInformationSerializer):
    """
    {
        "name": "Example Name",
        "email": "hello@example.com",
        "is_social_login": false,
        "login_type": "email",
        "password": "pass@1234",
        "country_code": "+91"
    }
    """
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
    language = serializers.CharField(required=False)

    
class EmailUpdateSerializer(serializers.Serializer):
    email = serializers.CharField(required=True)
    

class VerifyEmailOTPSerializer(serializers.Serializer):
    otp = serializers.CharField(required=True)
    otp_token = serializers.CharField(required=True)
    

