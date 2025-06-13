from typing import Any, Dict
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from drf_spectacular.utils import extend_schema
from common.authentication import SubscriptionMasterTokenAuthentication
from common.utils import ConfigurationsUtils


class UpdateSubscriptionMasterAPIView(APIView):
    """
    API endpoint for updating the subscription_master document.
    Requires token authentication.
    """
    authentication_classes = [SubscriptionMasterTokenAuthentication]
    permission_classes = []
    serializer_class = None

    @extend_schema(
        tags=["Admin - Configuration"],
        summary="Update Subscription Master",
        description="Updates the subscription_master document in MongoDB and KeyDB. "
                    "Requires a specific API token for authorization.",
        request=Dict[str, Any], # Expects a JSON object as request body
        responses={
            200: {"description": "Subscription master updated successfully."},
            400: {"description": "Bad Request - Invalid data or update failed."},
            401: {"description": "Authentication credentials were not provided or are invalid."}
        }
    )
    def put(self, request):
        """
        Handles PUT request to update the subscription_master.
        """
        data = request.data
        if not isinstance(data, dict):
            return Response(
                {"success": False, "error": "Invalid request data. Expected a JSON object."},
                status=status.HTTP_400_BAD_REQUEST
            )

        result = ConfigurationsUtils.update_subscription_master(data)

        if result.get("success"):
            return Response(result, status=status.HTTP_200_OK)
        else:
            # Provide more specific error status if possible, default to 400
            error_status = status.HTTP_500_INTERNAL_SERVER_ERROR \
                if "MongoDB" in result.get("error", "") or "KeyDB" in result.get("error", "") \
                else status.HTTP_400_BAD_REQUEST
            return Response(result, status=error_status)
