from rest_framework import serializers

class VersionCheckSerializer(serializers.Serializer):
    DEVICE_PLATFORM_CHOICES = [
        ("android", "Android"), ("ios", "iOS"),
    ]
    device_type = serializers.ChoiceField(choices=DEVICE_PLATFORM_CHOICES, default="android", help_text="device_type can be ios/android")
    app_version = serializers.CharField(help_text="version of the mobile app", required=True)

class VersionResponseSerializer(serializers.Serializer):
    versionCompatible = serializers.BooleanField(required=True)
    updateAvailable = serializers.BooleanField(required=True)


