from rest_framework import serializers

class VersionCheckSerializer(serializers.Serializer):
    DEVICE_PLATFORM_CHOICES = [
        ("android", "Android"),
        ("ios", "iOS"),
        ("web", "Web"),
    ]
    platform = serializers.ChoiceField(choices=DEVICE_PLATFORM_CHOICES, default="android", help_text="The platform of the app: ios, android, or web.")
    current_version = serializers.CharField(help_text="The current version of the app installed on the user's device.", required=True)


class VersionResponseSerializer(serializers.Serializer):
    update_required = serializers.BooleanField(help_text="Indicates if an update is required for the app.")
    is_force_update = serializers.BooleanField(help_text="Indicates if the update is mandatory (force update).")
    update_message = serializers.CharField(help_text="The message shown to users if an update is required.", allow_blank=True)
    app_url = serializers.CharField(help_text="The URL where the user can download or update the app.", allow_blank=True)


class CommonVersionResponseSerializer(serializers.Serializer):
    status_code = serializers.IntegerField(read_only=True, help_text="The status code of the response")
    success = serializers.BooleanField(read_only=True, help_text="Indicates if the request was successful")
    message = serializers.CharField(read_only=True, help_text="A message providing additional information about the response")
    body = VersionResponseSerializer()


class PlatformAppVersionDetailsSerializer(serializers.Serializer):
    min_version = serializers.CharField(required=True, help_text="Minimum required version (e.g., 1.0.0)")
    latest_version = serializers.CharField(required=True, help_text="Latest available version (e.g., 1.2.0)")
    update_message = serializers.CharField(required=False, allow_blank=True, help_text="Standard update message")
    force_update_message = serializers.CharField(required=False, allow_blank=True, help_text="Force update message")
    app_url = serializers.CharField(required=False, allow_blank=True, help_text="URL to the app store page")

class AppVersionConfigPlatformsSerializer(serializers.Serializer):
    android = PlatformAppVersionDetailsSerializer(required=False)
    ios = PlatformAppVersionDetailsSerializer(required=False)
    web = PlatformAppVersionDetailsSerializer(required=False)

class AppVersionConfigSerializer(serializers.Serializer):
    _id = serializers.CharField(required=True, help_text="The ID of the app version configuration")
    platforms = AppVersionConfigPlatformsSerializer(required=True)

class AppVersionAdminResponseSerializer(serializers.Serializer):
    status_code = serializers.IntegerField(read_only=True, help_text="The status code of the response")
    success = serializers.BooleanField(read_only=True, help_text="Indicates if the request was successful")
    message = serializers.CharField(read_only=True, help_text="A message providing additional information about the response")
    body = AppVersionConfigSerializer()

class AppVersionAdminUpdateSerializer(serializers.Serializer):
    _id = serializers.CharField(required=True, help_text="The ID of the app version configuration")
    platforms = AppVersionConfigPlatformsSerializer(required=True, help_text="Object containing version details for each platform (android, ios, web).")


class FrontendMiddleWareProxySerializer(serializers.Serializer):
    data = serializers.JSONField(required=True)


class FrontendMiddleWareProxyQPSerializer(serializers.Serializer):
    error_level = serializers.ChoiceField(choices=["info", "error"], required=True)