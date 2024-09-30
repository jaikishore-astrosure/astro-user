from rest_framework.views import APIView
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema

from common.services import MongoDBServiceManager
from config import MongoDBCollections
from common.utils import (ApiResponse)

import re

from .serializers import (VersionCheckSerializer, CommonVersionResponseSerializer)
# Create your views here.

class HeartBeatView(APIView):
    permission_classes = []
    authentication_classes = []
    serializer_class = None

    @extend_schema(
        tags=["Version & System API"],
        description='System HeartBeat Ping Check.',
        summary="HeartBeat Ping API."
    )
    def get(self, request, **kwargs):
        """
        This method is responsible for handling the GET request for the HeartBeatView.
        It returns a simple HTTP response indicating whether the server is up and running.

        Parameters:
        - request: The incoming HTTP request object.
        - kwargs: Additional keyword arguments passed to the view.

        Returns:
        - An HttpResponse object with a status code of 200 and the message "🟢 Server is up and running."
        """
        return HttpResponse("🟢 Server is up and running.")


class AppVersionAPIView(APIView):
    authentication_classes = [] # [CustomTokenAuthentication]  # Assuming you have a custom token authentication
    permission_classes = [] # [UserPermission]  # Assuming you have custom permissions
    serializer_class = VersionCheckSerializer
    
    def validate_request_data(self, request_data):
        try:
            current_version = request_data.get('current_version')
            platform = request_data.get('platform')

            if not current_version:
                return False, {'error': 'Current version is required.'}
            if not platform or platform not in ['ios', 'android', 'web']:
                return False, {'error': 'Invalid or missing platform. Must be one of "ios", "android", "web".'}
            try:
                if float(current_version) <= 0:
                    return False, {'error': 'The current version must be a positive number.'}
            except:
                return False, {'error': 'The current version must be a positive number.'}
                
            return True, {
                'current_version': current_version,
                'platform': platform
            }
        except Exception as e:
            print('An error occurred:', e)
            return False, {'error': 'An error occurred while validating the request data.'}

    def fetch_version_data(self, platform):
        # Fetch the app version details from MongoDB
        
        configurations_collection = MongoDBCollections.CONFIGURATIONS_COLLECTION
        mongodb_service_manager_object = MongoDBServiceManager()
        
        query = {"_id": "app_version_config"}
        projection = {f"platforms.{platform}": 1}
        
        result = mongodb_service_manager_object.read_document(
            collection_name=configurations_collection, 
            query=query,
            projection=projection
        )
        config = result.get('platforms', {}).get(platform, {})
        
        return config

    @extend_schema(
        tags=["Version & System API"],
        description='Available App Versioning API',
        summary="Version API",
        responses=CommonVersionResponseSerializer
    )
    def post(self, request, *args, **kwargs):
        try:
            is_valid, validation_result = self.validate_request_data(request.data)
            if not is_valid:
                return ApiResponse.error(data=validation_result)

            platform = validation_result.get('platform')
            current_version = float(validation_result.get('current_version'))

            # Fetch the version data from the database
            version_data = self.fetch_version_data(platform)

            if not version_data:
                return ApiResponse.not_found(data={'error': 'No version data found for the specified platform.'})

            latest_version = version_data.get('latest_version', 0)
            min_version = version_data.get('min_version', 0)
            force_update_message = version_data.get('force_update_message', '')
            update_message = version_data.get('update_message', '')
            app_url = version_data.get('app_url', '')

            # Determine if an update is required
            update_required = current_version < latest_version
            is_force_update = current_version < min_version
            
            # Set the appropriate update message
            update_message = (
                force_update_message if is_force_update else update_message if update_required else 'You are already using the latest version.'
            )
            
            response_data = {
                'update_required': update_required,
                'is_force_update': is_force_update,
                'update_message': update_message,
                'app_url': app_url
            }

            return ApiResponse.success(data=response_data)
        
        except Exception as e:
            print(f'An error occurred: {e}')
            return ApiResponse.internal_server_error(data={'error': 'An internal server error occurred.', 'exception': str(e)})


class AppVersionAPIView(APIView):
    authentication_classes = []  # Assuming you have a custom token authentication
    permission_classes = []  # Assuming you have custom permissions
    serializer_class = VersionCheckSerializer
    
    VERSION_PATTERN = r'^\d+\.\d+\.\d+$'  # Pattern for semantic versioning (e.g., 1.0.0)

    def validate_request_data(self, request_data):
        try:
            current_version = request_data.get('current_version')
            platform = request_data.get('platform')

            # Check if current_version is provided
            if not current_version:
                return False, {'error': 'Current version is required.'}

            # Check if platform is valid
            if not platform or platform not in ['ios', 'android', 'web']:
                return False, {'error': 'Invalid or missing platform. Must be one of "ios", "android", "web".'}

            # Validate the current_version format using regex for semantic versioning
            if not re.match(self.VERSION_PATTERN, current_version):
                return False, {'error': 'Invalid version format. It must follow the format: major.minor.patch (e.g., 1.0.0).'}

            # Return valid data if all checks pass
            return True, {
                'current_version': current_version,
                'platform': platform
            }

        except Exception as e:
            print('An error occurred:', e)
            return False, {'error': 'An error occurred while validating the request data.'}

    def fetch_version_data(self, platform):
        # Fetch the app version details from MongoDB
        configurations_collection = MongoDBCollections.CONFIGURATIONS_COLLECTION
        mongodb_service_manager_object = MongoDBServiceManager()
        
        query = {"_id": "app_version_config"}
        projection = {f"platforms.{platform}": 1}
        
        result = mongodb_service_manager_object.read_document(
            collection_name=configurations_collection, 
            query=query,
            projection=projection
        )
        config = result.get('platforms', {}).get(platform, {})
        
        return config

    def version_string_to_tuple(self, version_str):
        """
        Convert version string (e.g., '1.1.1') to a tuple of integers (1, 1, 1).
        """
        return tuple(map(int, version_str.split('.')))

    def is_valid_version_format(self, version_str):
        """
        Validate that the version string is in the format 'X.Y.Z' where X, Y, and Z are integers.
        """
        return bool(re.match(self.VERSION_PATTERN, version_str))

    @extend_schema(
        tags=["Version & System API"],
        description='Available App Versioning API',
        summary="Version API",
        responses=CommonVersionResponseSerializer
    )
    def post(self, request, *args, **kwargs):
        try:
            # Validate the request data
            is_valid, validation_result = self.validate_request_data(request.data)
            if not is_valid:
                return ApiResponse.error(data=validation_result)

            # Extract platform and current version from the validation result
            platform = validation_result.get('platform')
            current_version_str = validation_result.get('current_version')

            # Validate version format (e.g., 1.1.1)
            if not self.is_valid_version_format(current_version_str):
                return ApiResponse.error(data={'error': 'Invalid version format. Version should be in the format "major.minor.patch", e.g., 1.1.1.'})

            # Convert the current version to a tuple of integers (major, minor, patch)
            current_version = self.version_string_to_tuple(current_version_str)

            # Fetch the version data from MongoDB for the specified platform
            version_data = self.fetch_version_data(platform)

            # Handle the case where no version data is found
            if not version_data:
                return ApiResponse.not_found(data={'error': f'No version data found for platform: {platform}'})

            # Extract versioning information from the fetched data
            latest_version_str = version_data.get('latest_version', '0.0.0')
            min_version_str = version_data.get('min_version', '0.0.0')
            force_update_message = version_data.get('force_update_message', '')
            update_message = version_data.get('update_message', '')
            app_url = version_data.get('app_url', '')

            # Convert MongoDB versions to tuples
            latest_version = self.version_string_to_tuple(latest_version_str)
            min_version = self.version_string_to_tuple(min_version_str)

            # Compare current version with the versions from MongoDB
            current_major, current_minor, current_patch = current_version
            latest_major, latest_minor, latest_patch = latest_version
            min_major, min_minor, min_patch = min_version

            # Initialize update flags
            update_required = False
            is_force_update = False

            # Check if a force update is required (major version difference)
            if current_major < min_major:
                is_force_update = True
                update_message = force_update_message
            # Check if an update is required (minor or patch version difference)
            elif current_major == latest_major and (current_minor < latest_minor or current_patch < latest_patch):
                update_required = True
                update_message = update_message

            # If the current version is already up-to-date
            if not update_required and not is_force_update:
                update_message = 'You are already using the latest version.'

            # Prepare the response data
            response_data = {
                'update_required': update_required,
                'is_force_update': is_force_update,
                'update_message': update_message,
                'app_url': app_url
            }

            # Return a successful response
            return ApiResponse.success(data=response_data)

        except Exception as e:
            # Handle unexpected exceptions
            print(f'An error occurred: {e}')
            return ApiResponse.internal_server_error(data={'error': 'An internal server error occurred.', 'exception': str(e)})
