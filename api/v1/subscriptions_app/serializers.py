from rest_framework import serializers
from common.utils import DEVICE_TYPE_CHOICE_LIST, LANGUAGE_CODE_CHOICE_LIST, LOGIN_TYPE_CHOICE_LIST


class UserLanguageInputSerializer(serializers.Serializer):
    language = serializers.ChoiceField(choices=LANGUAGE_CODE_CHOICE_LIST, default="en", help_text="Language code for user preferences")
    
    
class SearchInputSerializer(serializers.Serializer):
    q = serializers.CharField(help_text="The search query to be processed.")


class PageNumberSerializer(serializers.Serializer):
    page = serializers.CharField(required=False, help_text="The page number.")


class ProfileIdInputSerializer(serializers.Serializer):
    profile_id = serializers.CharField(required=True)


class SubscriptionCommonResponseSerializer(serializers.Serializer):
    status_code = serializers.IntegerField(read_only=True, help_text="The status code of the response")
    success = serializers.BooleanField(read_only=True, help_text="Indicates if the request was successful")
    message = serializers.CharField(read_only=True, help_text="A message providing additional information about the response")
    body = serializers.JSONField(default=dict, help_text="The detailed body of the response")


# ---- Start Current Subscription Serializer ----+

class SubProfileSerializer(serializers.Serializer):
    max_count = serializers.IntegerField(help_text="Maximum number of profiles the user can add.")
    title = serializers.CharField(help_text="Title of the feature.")
    body = serializers.CharField(help_text="Detailed description of the feature.")

class CompatibilityCompareSerializer(serializers.Serializer):
    max_count = serializers.IntegerField(help_text="Maximum number of compatibility comparisons allowed.")
    title = serializers.CharField(help_text="Title of the compatibility comparison feature.")
    body = serializers.CharField(help_text="Detailed description of the compatibility comparison feature.")

class ReportSerializer(serializers.Serializer):
    enabled = serializers.BooleanField(help_text="Indicates whether the feature is enabled or not.")
    title = serializers.CharField(help_text="Title of the report feature.")
    body = serializers.CharField(help_text="Detailed description of the report feature.")

class PackageSerializer(serializers.Serializer):
    package_valid_till = serializers.DateField(help_text="Expiration date of the user's current package.")
    current_package_name = serializers.CharField(help_text="Name of the user's current subscription package.")
    show_package_expiry = serializers.BooleanField(help_text="Flag indicating whether to display the package expiry information.")
    add_sub_profile = SubProfileSerializer(help_text="Details about the add sub-profile feature.")
    compatibility_compare = CompatibilityCompareSerializer(help_text="Details about the compatibility comparison feature.")
    life_report = ReportSerializer(help_text="Details about the life report feature.")
    compatibility_report = ReportSerializer(help_text="Details about the compatibility report feature.")


class CurrentSubscriptionSerializer(SubscriptionCommonResponseSerializer):
    body = PackageSerializer()

# ---- End Current Subscription Serializer ----