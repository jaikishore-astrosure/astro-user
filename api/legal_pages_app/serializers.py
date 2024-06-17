from rest_framework import serializers


class FacebookCallbackSerializer(serializers.Serializer):
    signed_request = serializers.CharField(required=True)

class FacebookDataDeletionSerializer(serializers.Serializer):
    id = serializers.CharField(required=True)

