from django.utils.translation import gettext as _
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response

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


class CurrentSubscriptionView(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = serializers.CurrentSubscriptionSerializer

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
            200: serializers.CurrentSubscriptionSerializer,  # Successful response with package details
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
        
        user_id = request.user.get('id', None)
        profile_id = request.query_params.get('profile_id', None)
        
        # Validate input parameters.
        if not ValidationHelper.validate_object_id(object_id=user_id):
            return ApiResponse.auth_failed(
                response=response,
                data={
                    "error_code": "INVALID_USER_ID",
                    "error": "You do not have permission to perform this action.",
                    "user_id": user_id
                },
                debug_info={
                    "exception": "InvalidUserIDException",
                    "detail": "The provided user ID '{}' is invalid or unauthorized.".format(user_id)
                },
                message="Permission denied. Please check your credentials or contact support."
            )
            
        if not ValidationHelper.validate_object_id(object_id=profile_id):
            return ApiResponse.error(
                response=response,
                data={
                    "error_code": "INVALID_PROFILE_ID",
                    "error": "The profile you are trying to access is unavailable.",
                    "profile_id": profile_id
                },
                debug_info={
                    "exception": "InvalidProfileIDException",
                    "detail": "Profile ID '{}' is invalid or does not exist.".format(profile_id)
                },
                message="We couldn't find your profile. Please try again or contact support if the issue persists."
            )

        query = {
            "_id": ObjectId(profile_id),
            "user_id": ObjectId(user_id),
            'is_active': True
        }
        print('query: ', query)
        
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
            return ApiResponse.not_found(
                response=response,
                data={
                    "error_code": "PROFILE_NOT_FOUND",
                    "error": "The user profile you are trying to access does not exist. Please check the profile ID and try again."
                },
                message="User profile not found. Please verify the profile ID and try again."
            )

        response_data = {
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
        
        return ApiResponse.success(response=response, data=response_data)


