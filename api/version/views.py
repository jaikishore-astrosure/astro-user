from rest_framework.views import APIView
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema, OpenApiResponse

from rest_framework.response import Response

from common import (
    CustomTokenAuthentication, 
    UserPermission, 
    ValidationHelper
)

from common.services import MongoDBServiceManager
from config import Constants, MongoDBCollections
from common.utils import (get_traceback_str, 
                          ApiResponse, CookieService, 
                          get_language_config)


# from apps.version.models import Version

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
