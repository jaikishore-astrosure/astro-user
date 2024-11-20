from django.utils.translation import gettext as _
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
import traceback

from . import serializers

from common.utils.mongo_utils import (
    fetch_user_profile
)

from common import (
    CustomTokenAuthentication, 
    UserPermission, 
    ValidationHelper
)

from common.utils import (
    ApiResponse, 
    CookieService, 
    get_language_config, 
    get_configurations,
    execution_timer
)

from common.decorators import log_execution_time

from bson import ObjectId
from icecream import ic as pretty_print

import logging
logger = logging.getLogger(__name__)

# Create your views here.

def _internal_error_response(response, exception):
    """Handles internal server error responses."""
    return ApiResponse.internal_server_error(
        response=response,
        data={
            "error": "Oops! Something went wrong. Please try again shortly or contact support for help.",
            "exception": str(exception)
        },
        traceback_info=traceback.format_exc(),
        exception_class=exception.__class__.__name__,
        exception_info=str(exception)
    )

class SubscriptionDetailsView(APIView):
    """
    Retrieve the user's current subscription details, including package validity, package name, and feature availability.
    """
    
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.DetailsSubscriptionSerializer

    @log_execution_time
    @extend_schema(
        tags=["User Subscription"],
        description="Retrieve the user's current subscription details, including package validity, package name, and feature availability.",
        summary="Get User Current Subscription",
        parameters=[
            serializers.UserLanguageInputSerializer,  # Language input (optional)
            serializers.ProfileIdInputSerializer,  # Profile ID input (if applicable)
        ],
        responses={
            200: serializers.DetailsSubscriptionSerializer,  # Successful response with package details
            400: "Bad Request - Invalid inputs provided",
            404: "Not Found - User subscription details not found",
        },
    )
    def get(self, request, *arg, **kwargs):
        """
        Retrieve the user's current subscription details, including package validity, package name, and feature availability.

        Parameters:
        - `profile_id`: The ID of the user profile to be retrieved (if applicable)

        Returns:
        - 200: A JSON object containing the current subscription details
        - 400: Bad Request - Invalid inputs provided
        - 404: Not Found - User subscription details not found
        """
        response = Response()

        try:
            user_id = request.user.get('id', None)
            profile_id = request.query_params.get('profile_id', None)

            # Validate user ID
            if not ValidationHelper.validate_object_id(user_id):
                return self._invalid_input_response(
                    response=response,
                    error_code="INVALID_USER_ID",
                    error_message="You do not have permission to perform this action.",
                    debug_detail=f"The provided user ID '{user_id}' is invalid or unauthorized."
                )

            # Validate profile ID
            if not ValidationHelper.validate_object_id(profile_id):
                return self._invalid_input_response(
                    response=response,
                    error_code="INVALID_PROFILE_ID",
                    error_message="The profile you are trying to access is unavailable.",
                    debug_detail=f"Profile ID '{profile_id}' is invalid or does not exist."
                )

            # Query user profile
            query = {
                "_id": ObjectId(profile_id),
                "user_id": ObjectId(user_id),
                'is_active': True
            }
            
            projection = {
                "_id": 0,
                # "username": 1,
                # "first_name": 1,
                # "last_name":1,
                # "full_name": 1,
                # "gender": 1,
                # "date_of_birth": 1,
                # "birth_time": 1,
                # "place_of_birth": 1,
                # 'country_code': 1,
                # "mobile_number": 1,
                # "email": 1,
                # "default_language": 1,
                # "default_astrology": 1,
                # "is_default": 1,
                # "is_primary_profile": 1,
                # 'profile_image_url': 1,
                # 'panchang_preferred_location': 1,
                # 'planetary_positions_location': 1
            }
            
            profile = fetch_user_profile(query=query, projection=projection)

            if not profile:
                return self._not_found_response(
                    response=response,
                    error_code="PROFILE_NOT_FOUND",
                    error_message="The user profile you are trying to access does not exist."
                )

            # Subscription details response
            response_data = self._get_subscription_details()
            return ApiResponse.success(response=response, data=response_data)

        except Exception as exception:
            return _internal_error_response(response, exception)

    def _get_subscription_details(self):
        """Helper method to provide subscription details."""
        return {
            "package_valid_till": "2024-12-24",
            "current_package_name": "Premium",
            "show_package_expiry": False,
            "add_sub_profile": {
                "max_count": 3,
                "title": "Premium feature",
                "body": "Get the Premium membership to add one profile"
            },
            "compatibility_compare": {
                "max_count": 5,
                "title": "Check compatibility once",
                "body": "Premium subscription offers single compatibility check"
            },
            "life_report": {
                "enabled": False,
                "title": "Life report unavailable",
                "body": "Upgrade to premium for life reports"
            },
            "compatibility_report": {
                "enabled": True,
                "title": "Compatibility report available",
                "body": "Premium membership includes compatibility reports"
            }
        }

    def _invalid_input_response(self, response, error_code, error_message, debug_detail):
        """Handles invalid input responses."""
        return ApiResponse.error(
            response=response,
            data={
                "error_code": error_code,
                "error": error_message
            },
            debug_info={
                "exception": "InvalidInputException",
                "detail": debug_detail
            },
            message=error_message
        )

    def _not_found_response(self, response, error_code, error_message):
        """Handles not found responses."""
        return ApiResponse.not_found(
            response=response,
            data={
                "error_code": error_code,
                "error": error_message
            },
            message=error_message
        )


