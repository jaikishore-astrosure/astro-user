from rest_framework import serializers

class IPAddressSerializer(serializers.Serializer):
    """
    Serializer for validating IP address and comment.
    """
    ip_address = serializers.IPAddressField(
        required=True,
        help_text="The IP address to add to the MongoDB Atlas access list.",
        label="IP Address"
    )
    comment = serializers.CharField(
        max_length=255,
        required=True,
        help_text="A comment describing the reason for adding this IP address.",
        label="Comment"
    )
