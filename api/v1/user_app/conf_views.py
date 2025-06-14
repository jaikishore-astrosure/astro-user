import logging
from typing import Any, Dict
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiTypes
from common.authentication import AdminTokenAuthentication
from common.utils import ConfigurationsUtils, ApiResponse
from api.version.serializers import (
    AppVersionConfigSerializer,
    AppVersionAdminResponseSerializer,
    AppVersionAdminUpdateSerializer
)

logger = logging.getLogger(__name__)


class SubscriptionMasterAdminAPIView(APIView):
    """
    API View for managing subscription master configuration.

    This view provides endpoints for administrators to:
    - Update the subscription master configuration in both MongoDB and KeyDB
    - Retrieve the subscription master configuration from either MongoDB or KeyDB

    Authentication:
        Requires AdminTokenAuthentication for all operations.

    Methods:
        put: Updates the subscription master configuration
        get: Retrieves the subscription master configuration

    Returns:
        Response: Standardized API response with appropriate status codes and messages
    """

    authentication_classes = [AdminTokenAuthentication]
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
            return ApiResponse.error(data={'error': "Invalid request data. Expected a JSON object."})

        result = ConfigurationsUtils.update_subscription_master(data)

        if result.get("success"):
            return ApiResponse.success(data={"message": result.get("message", "Subscription master updated successfully.")})
        else:
            # Provide more specific error status if possible, default to 400
            error_status = status.HTTP_500_INTERNAL_SERVER_ERROR \
                if "MongoDB" in result.get("error", "") or "KeyDB" in result.get("error", "") \
                else status.HTTP_400_BAD_REQUEST

            if error_status == status.HTTP_500_INTERNAL_SERVER_ERROR:
                result["error"] =  result.get("error") or "Unknown error occurred in updating subscription master."
                logger.error(result.get("error"))
                raise Exception(result.get("error"))
            else:
                return ApiResponse.error(data={"error": result.get("error", "Failed to update subscription master.")})

    @extend_schema(
        tags=["Admin - Configuration"],
        summary="Get Subscription Master",
        description="Retrieves the subscription_master document from the specified source (MongoDB or KeyDB).",
        parameters=[
            OpenApiParameter(
                name='source',
                description='The source to read from (mongodb or keydb). Defaults to mongodb.',
                required=False,
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                enum=['mongodb', 'keydb']
            )
        ],
        responses={
            200: {"description": "Subscription master data retrieved successfully."},
            400: {"description": "Bad Request - Invalid source specified."},
            404: {"description": "Not Found - Document or key not found in the specified source."},
            500: {"description": "Internal Server Error - Error fetching data."}
        }
    )
    def get(self, request):
        """
        Handles GET request to retrieve the subscription_master.
        """
        source = request.query_params.get('source', 'mongodb').lower()

        if source not in ['mongodb', 'keydb']:
            return ApiResponse.error(data={'error': "Invalid source specified. Choose 'mongodb' or 'keydb'."})

        result = ConfigurationsUtils.get_subscription_master(source=source)

        if result.get("success"):
            return ApiResponse.success(data=result)
        elif "not found" in result.get("error", "").lower():
            return ApiResponse.not_found(data=result)
        else:
            # Distinguish between bad request (e.g. invalid source from util, though filtered above)
            # and other server errors
            if "invalid source" in result.get("error", "").lower():
                 return ApiResponse.error(data=result)
            
            raise Exception(result.get("error"))


class AppVersionManagementAPIView(APIView):
    """
    API endpoint for managing app version configurations.
    
    This view provides endpoints to retrieve and update app version configurations
    for different platforms (e.g., Android, iOS). The configurations are stored in
    both MongoDB and KeyDB for redundancy and performance.
    
    Authentication:
        Requires AdminTokenAuthentication for all operations.
    
    Available Operations:
        - GET: Retrieve app version configuration from specified source (MongoDB/KeyDB)
        - PUT: Update app version configuration in both MongoDB and KeyDB
    
    The configuration data includes platform-specific version information and
    update requirements for mobile applications.
    """
    
    authentication_classes = [AdminTokenAuthentication]
    permission_classes = []
    serializer_class = None
    
    @extend_schema(
        tags=["Admin - Configuration"],
        summary="Get App Version Configuration",
        description="Retrieves the app version configuration from the specified source (MongoDB or KeyDB).",
        parameters=[
            OpenApiParameter(
                name='source',
                description='The source to read from (mongodb or keydb). Defaults to mongodb.',
                required=False,
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                enum=['mongodb', 'keydb']
            )
        ],
        responses={
            200: AppVersionAdminResponseSerializer,
            400: {"description": "Bad Request - Invalid source specified."},
            401: {"description": "Authentication credentials were not provided or are invalid."},
            403: {"description": "Permission denied."},
            404: {"description": "Not Found - Configuration not found in the specified source."},
            500: {"description": "Internal Server Error - Error fetching data."}
        }
    )
    def get(self, request, *args, **kwargs):
        source = request.query_params.get('source', 'mongodb').lower()
        
        if source not in ['mongodb', 'keydb']:
            return ApiResponse.error(
                data={'error': "Invalid source specified. Choose 'mongodb' or 'keydb'."}
            )

        result = ConfigurationsUtils.get_app_version_config(source=source)

        if result.get("success"):
            # The data from ConfigurationsUtils.get_app_version_config is already in the format:
            # {"platforms": {...}} which AppVersionConfigSerializer expects.
            serializer = AppVersionConfigSerializer(data=result.get("data"))
            if serializer.is_valid():
                return ApiResponse.success(data=serializer.validated_data)
            else:
                # This might happen if data structure from util is unexpectedly different
                logger.error(f"Serialization failed for app_version_config from {source}: {serializer.errors}")
                return ApiResponse.error(data=serializer.errors)
        elif "not found" in result.get("error", "").lower():
            return ApiResponse.not_found(data={'error': result.get("error")})
        else:
            raise Exception(result.get("error"))

    @extend_schema(
        tags=["Admin - Configuration"], # Changed tag
        summary="Update App Version Configuration",
        description="Updates the app version configuration in both MongoDB and KeyDB.",
        request=AppVersionAdminUpdateSerializer,
        responses={
            200: AppVersionAdminResponseSerializer,
            400: {"description": "Bad Request - Invalid data."},
            401: {"description": "Authentication credentials were not provided or are invalid."},
            403: {"description": "Permission denied."},
            500: {"description": "Internal Server Error - Error updating data."}
        }
    )
    def put(self, request, *args, **kwargs):
        request_serializer = AppVersionAdminUpdateSerializer(data=request.data)
        if not request_serializer.is_valid():
            return ApiResponse.error(data=request_serializer.errors)

        platforms_data = request_serializer.validated_data #.get("platforms")
        
        result = ConfigurationsUtils.update_app_version_config(platforms_data=platforms_data)

        if result.get("success"):
            # For the response, serialize the data that was intended to be saved.
            response_serializer = AppVersionConfigSerializer(data=platforms_data)
            if response_serializer.is_valid():
                return ApiResponse.success(
                    data={"message": result.get("message", "App version configuration updated successfully.")}
                )
                
            else:
                # This case indicates an issue with data consistency or serializer definition
                logger.error(f"Serialization failed for app_version_config after update: {response_serializer.errors}")
                return ApiResponse.error(
                    data=response_serializer.errors
                )
        else:
            raise Exception(result.get("error"))
