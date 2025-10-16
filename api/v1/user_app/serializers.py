import base64
from rest_framework import serializers
from common.utils import DEVICE_TYPE_CHOICE_LIST, LANGUAGE_CODE_CHOICE_LIST, LOGIN_TYPE_CHOICE_LIST, PLATFORM_TYPE_CHOICE_LIST


class UserLanguageInputSerializer(serializers.Serializer):
    language = serializers.ChoiceField(choices=LANGUAGE_CODE_CHOICE_LIST, default="en", help_text="Language code for user preferences")
    
    
class SearchInputSerializer(serializers.Serializer):
    q = serializers.CharField(help_text="The search query to be processed.")
    
    
class PlaceIdInputSerializer(serializers.Serializer):
    place_id = serializers.CharField(required=True, help_text="The place ID to be processed.")

class PageNumberSerializer(serializers.Serializer):
    page = serializers.CharField(required=False, help_text="The page number.")


class ProfileIdInputSerializer(serializers.Serializer):
    profile_id = serializers.CharField(required=True)


class CommonResponseSerializer(serializers.Serializer):
    status_code = serializers.IntegerField(read_only=True, help_text="The status code of the response")
    success = serializers.BooleanField(read_only=True, help_text="Indicates if the request was successful")
    message = serializers.CharField(read_only=True, help_text="A message providing additional information about the response")
    body = serializers.JSONField(default=dict, help_text="The detailed body of the response")


class UserDeviceInformationSerializer(serializers.Serializer):
    user_device_token = serializers.CharField(required=False, help_text="Token for the user's device")
    platform_type = serializers.CharField(required=False, help_text="Type of platform (e.g., iOS, Android, Web)")
    device_type = serializers.ChoiceField(required=True, choices=DEVICE_TYPE_CHOICE_LIST, help_text="Type of device")
    ip_address = serializers.CharField(required=True, help_text="IP address of the user")
    default_language = serializers.ChoiceField(choices=LANGUAGE_CODE_CHOICE_LIST, default="en", help_text="Default language preference")

    def validate_platform_type(self, value):
        allowed_values = [choice[0] for choice in PLATFORM_TYPE_CHOICE_LIST]
        if value and value.lower() not in allowed_values:
            raise serializers.ValidationError(
                f"Invalid platform_type. Allowed values are: {', '.join(allowed_values)}."
            )
        return value.lower()  # optionally normalize it


class UserLoginSerializer(UserDeviceInformationSerializer):
    email = serializers.EmailField(required=False, help_text="Email address of the user")
    is_social_login = serializers.BooleanField(required=True, help_text="Indicates if the login is via social media")
    login_type = serializers.ChoiceField(required=True, choices=LOGIN_TYPE_CHOICE_LIST, help_text="Type of login")
    country_code = serializers.CharField(default="+91", help_text="Country code for the user's mobile number")
    mobile_number = serializers.CharField(required=False, help_text="Mobile number of the user")
    user_type = serializers.CharField(default="customer", help_text="Type of user (e.g., customer, admin)")
    access_token = serializers.CharField(required=False, help_text="Access token for the user")


class GetLoginSuccessResponseSerializers(serializers.Serializer):
    otp_block_status = serializers.BooleanField(read_only=True)
    otp_timer_duration_seconds = serializers.IntegerField(read_only=True)
    token = serializers.CharField(read_only=True)
    expiry = serializers.IntegerField(read_only=True)
    registration_required = serializers.BooleanField(read_only=True)
    is_previous_login = serializers.BooleanField(read_only=True)


class ResponseAuthLoginSerializer(CommonResponseSerializer):
    body = serializers.ListSerializer(child=GetLoginSuccessResponseSerializers())


class ResponseBodyOtpVerifySerializer(serializers.Serializer):
    id = serializers.CharField(read_only=True)
    profile_id = serializers.CharField(read_only=True)
    otp_block_status = serializers.BooleanField(read_only=True)
    otp_counter = serializers.IntegerField(read_only=True)
    otp_max_tries = serializers.IntegerField(read_only=True)
    otp_timer_duration_seconds = serializers.IntegerField(read_only=True)
    auth_token = serializers.CharField(read_only=True)
    expiry = serializers.IntegerField(read_only=True)
    registration_required = serializers.BooleanField(read_only=True)
    is_previous_login = serializers.BooleanField(read_only=True)


class ResponseOtpVerifySerializer(CommonResponseSerializer):
    body = serializers.ListSerializer(child=ResponseBodyOtpVerifySerializer())


class UserOTPSerializer(serializers.Serializer):
    user_device_token = serializers.CharField(required=True, help_text="Token for the user's device")
    otp = serializers.CharField(required=True, help_text="One-time password (OTP)")


class LocationObjectSerializer(serializers.Serializer):
    country = serializers.CharField(read_only=True, help_text="Country of the location")
    country_code = serializers.CharField(read_only=True, help_text="Country code of the location")
    region = serializers.CharField(read_only=True, help_text="Region of the location")
    city = serializers.CharField(read_only=True, help_text="City of the location")
    latitude = serializers.CharField(read_only=True, help_text="Latitude of the location")
    longitude = serializers.CharField(read_only=True, help_text="Longitude of the location")
    timezone = serializers.CharField(read_only=True, help_text="Timezone of the location")
    postal_code = serializers.CharField(read_only=True, help_text="Postal code of the location")
    utc_offset = serializers.CharField(read_only=True, help_text="UTC offset of the location")
    
    
class PlaceOfBirthObjectSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    city_name = serializers.CharField(read_only=True)
    state_name = serializers.CharField(read_only=True)
    country_name = serializers.CharField(read_only=True)
    iso2 = serializers.CharField(read_only=True)
    latitude = serializers.CharField(read_only=True)
    longitude = serializers.CharField(read_only=True)
    timezone = serializers.CharField(read_only=True)
    utc_offset = serializers.CharField(read_only=True)
    display_name = serializers.CharField(read_only=True)

    
class GetUserProfileSerializer(serializers.Serializer):
    # user_id = serializers.CharField(read_only=True, default='6673bf731477fb9482cb00be', help_text="User ID")
    profile_id = serializers.CharField(read_only=True, default='6673bf751477fb9482cb00c0', help_text="Profile ID")
    username = serializers.CharField(read_only=True, help_text="Username of the User")
    first_name = serializers.CharField(read_only=True, help_text="First Name of the User")
    last_name = serializers.CharField(read_only=True, help_text="Last Name of the User")
    full_name = serializers.CharField(read_only=True, help_text="Full Name of the User")
    gender = serializers.CharField(read_only=True, help_text="Gender of the User")
    date_of_birth = serializers.CharField(read_only=True, help_text="Date of Birth in YYYY-MM-DD format")
    birth_time = serializers.CharField(read_only=True, help_text="Time of Birth in HH:MM format")
    current_location = LocationObjectSerializer(read_only=True, help_text="Location Object containing city, state, country, and pincode")
    place_of_birth = PlaceOfBirthObjectSerializer(read_only=True, help_text="Place of birth Object containing city, state, country, and pincode")
    mobile_number = serializers.CharField(read_only=True, help_text="Mobile Number of the User")
    email = serializers.CharField(read_only=True, help_text="Email of the User")
    default_language = serializers.CharField(read_only=True, help_text="Default Language of the User")
    default_astrology = serializers.CharField(read_only=True, help_text="Default Astrology Preference of the User")
    # date_of_join = serializers.CharField(read_only=True, help_text="Date of Joining")
    # is_primary_profile = serializers.BooleanField(read_only=True, help_text="Is this the Primary Profile?")
    # is_active = serializers.BooleanField(read_only=True, help_text="Is the Profile Active?")


class ResponseUserProfileSerializer(CommonResponseSerializer):
    body = serializers.ListSerializer(child=GetUserProfileSerializer(), help_text="A list of user profiles")

class RequestUpdateUserProfileSerializer(serializers.Serializer):
    first_name = serializers.CharField(required=False, help_text="First Name of the User")
    last_name = serializers.CharField(required=False, help_text="last Name of the User")
    gender = serializers.CharField(required=False, help_text="Gender of the User")
    date_of_birth = serializers.CharField(required=False, help_text="Date of Birth in YYYY-MM-DD format")
    birth_time = serializers.CharField(required=False, help_text="Time of Birth in HH:MM format")
    place_of_birth = PlaceOfBirthObjectSerializer(read_only=True, help_text="Place of birth Object containing city, state, country, and pincode")
    

class EmailUpdateSerializer(serializers.Serializer):
    email = serializers.CharField(required=True, help_text="New email address to be updated")
    
    
class MobileUpdateSerializer(serializers.Serializer):
    country_code = serializers.CharField(default="+91", help_text="Country code for the user's mobile number")
    mobile_number = serializers.CharField(required=True, help_text="New mobile number to be updated")


class VerifyEmailOTPSerializer(serializers.Serializer):
    otp = serializers.CharField(required=True, help_text="OTP sent to the user's email")
    otp_token = serializers.CharField(required=True, help_text="Token associated with the OTP")
    

class BodyCitySearchSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True, help_text="The ID of the city.")
    city_name = serializers.CharField(read_only=True, help_text="The name of the city.")
    state_name = serializers.CharField(read_only=True, help_text="The name of the state.")
    country_name = serializers.CharField(read_only=True, help_text="The name of the country.")
    iso2 = serializers.CharField(read_only=True, help_text="The ISO2 code of the country.")
    latitude = serializers.CharField(read_only=True, help_text="The latitude of the city.")
    longitude = serializers.CharField(read_only=True, help_text="The longitude of the city.")
    timezone = serializers.CharField(read_only=True, help_text="The timezone of the city.")
    utc_offset = serializers.CharField(read_only=True, help_text="The utc offset of the city.")
    display_name = serializers.CharField(read_only=True, help_text="The display name of the city, including city, state, and country.")


class ResponseCitySearchSerializer(CommonResponseSerializer):
    body = serializers.ListSerializer(child=BodyCitySearchSerializer(), help_text="A list of city search results, serialized using BodyCitySearchSerializer.")


class ImageUploadSerializer(ProfileIdInputSerializer):
    image = serializers.CharField(required=True, help_text="Image to be uploaded")


class LocationSearchSerializer(serializers.Serializer):
    city_name = serializers.CharField(required=True,  help_text="The name of the city.")
    state_name = serializers.CharField(required=True,  help_text="The name of the state.")
    country_name = serializers.CharField(required=True,  help_text="The name of the country.")
    pincode = serializers.IntegerField(required=True,  help_text="The pincode of the area/city.")


class BodyLocationSearchSerializer(serializers.Serializer):
    lat = serializers.CharField(read_only=True, help_text="The lat.")
    lng = serializers.CharField(read_only=True, help_text="The lng.")


class ResponseLocationSearchSerializer(CommonResponseSerializer):
    body = serializers.ListSerializer(child=BodyLocationSearchSerializer(), help_text="A list of city search results, serialized using BodyCitySearchSerializer.")


class FeedbackSerializer(serializers.Serializer):
    feedback_text_1 = serializers.CharField(max_length=150 * 5, required=True, help_text="User's suggestion (max 150 words)")
    feedback_text_2 = serializers.CharField(max_length=500 * 5, required=True, help_text="User's feedback (max 500 words)")
    attachments = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_empty=True,
        help_text="List of base64 encoded image data (raw_binary_image_1, raw_binary_image_2)"
    )

    def validate_feedback_text_1(self, value):
        if len(value.split()) > 150:
            raise serializers.ValidationError("Suggestion cannot exceed 150 words.")
        return value

    def validate_feedback_text_2(self, value):
        if len(value.split()) > 500:
            raise serializers.ValidationError("Feedback cannot exceed 500 words.")
        return value

    def validate_attachments(self, value):
        allowed_mime_types = ['image/png', 'image/jpeg']
        for i, file_content_base64 in enumerate(value):
            try:
                decoded_content = base64.b64decode(file_content_base64)
            except Exception:
                raise serializers.ValidationError(f"Attachment {i+1} is not valid base64 encoded.")

            if len(decoded_content) > 2 * 1024 * 1024:
                raise serializers.ValidationError(f"Attachment {i+1} exceeds the 2MB size limit.")

            if decoded_content.startswith(b'\x89PNG\r\n\x1a\n'):
                mime_type = 'image/png'
            elif decoded_content.startswith(b'\xFF\xD8\xFF'):
                mime_type = 'image/jpeg'
            else:
                mime_type = 'application/octet-stream'

            if mime_type not in allowed_mime_types:
                raise serializers.ValidationError(f"Attachment {i+1} has an unsupported file type. Only PNG, JPG, JPEG are allowed.")
        return value


class RedeemCouponRequestSerializer(serializers.Serializer):
    coupon_code = serializers.CharField(required=True)

class RedeemCouponResponseSerializer(serializers.Serializer):
    status = serializers.CharField(required=True)
    title = serializers.CharField(required=True)
    message = serializers.CharField(required=True)