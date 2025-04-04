from django.conf import settings
from rest_framework.views import APIView
# from django.http import HttpResponse
from drf_spectacular.utils import extend_schema

from common.services import (MongoDBServiceManager, KeyDBServiceManager)
from config import MongoDBCollections
from common.utils import ApiResponse
from common.middleware.frontend_middleware_proxy import trigger_logging

import re

from config.constants import Constants
from .serializers import (
    VersionCheckSerializer, 
    CommonVersionResponseSerializer, 
    FrontendMiddleWareProxySerializer, 
    FrontendMiddleWareProxyQPSerializer
)

# Create your views here.

class HeartBeatView(APIView):
    permission_classes: list = []
    authentication_classes: list = []
    serializer_class: None = None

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
        return ApiResponse.success(data={"message": "🟢 User Server is up and running."})


class AppVersionAPIView(APIView):
    authentication_classes: list = []
    permission_classes: list = []
    serializer_class = VersionCheckSerializer
    
    VERSION_PATTERN = r'^\d+\.\d+\.\d+$'

    def validate_request_data(self, request_data):
        current_version = request_data.get('current_version')
        platform = request_data.get('platform')

        if not current_version:
            return False, {'error': 'Current version is required.'}

        if not platform or platform not in ['ios', 'android', 'web']:
            return False, {'error': 'Invalid or missing platform. Must be one of "ios", "android", "web".'}

        if not re.match(self.VERSION_PATTERN, current_version):
            return False, {'error': 'Invalid version format. It must follow the format: major.minor.patch (e.g., 1.0.0).'}

        return True, {'current_version': current_version, 'platform': platform}

    def fetch_version_config(self, platform):
        version_config = self.fetch_version_data_from_keydb()
        
        if not version_config:
            version_config = self.fetch_version_data_from_mongo()
            
            self.set_version_data_in_keydb(version_config)
        
        return version_config
    
    def fetch_version_data_from_mongo(self):
        configurations_collection = MongoDBCollections.CONFIGURATIONS_COLLECTION
        mongodb_service_manager_object = MongoDBServiceManager()
        
        query = {"_id": "app_version_config"}
        # projection = {f"platforms.{platform}": 1}
        
        result = mongodb_service_manager_object.read_document(
            collection_name=configurations_collection, 
            query=query
        )
        return result #.get('platforms', {}).get(platform, {})

    def fetch_version_data_from_keydb(self):
        keydb = KeyDBServiceManager(db_index=settings.AUTH_DB_INDEX)
        return keydb.get("app_version_config")
    
    def set_version_data_in_keydb(self, version_data):
        keydb = KeyDBServiceManager(db_index=settings.AUTH_DB_INDEX)
        return keydb.set("app_version_config", version_data, expiry=Constants.APP_VERSION_CONFIG_EXPIRY)

    def version_string_to_tuple(self, version_str):
        return tuple(map(int, version_str.split('.')))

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

            platform = validation_result['platform']
            current_version = self.version_string_to_tuple(validation_result['current_version'])

            version_config = self.fetch_version_config(platform)
                
            version_data = version_config.get('platforms', {}).get(platform, {})
            
            if not version_data:
                return ApiResponse.not_found(data={'error': f'No version data found for platform: {platform}'})

            min_version = self.version_string_to_tuple(version_data.get('min_version', '0.0.0'))
            latest_version = self.version_string_to_tuple(version_data.get('latest_version', '0.0.0'))
            
            is_force_update = False
            update_required = False
            update_message = version_data.get('update_message', '')
            force_update_message = version_data.get('force_update_message', '')

            # First, check if current version is at least the minimum version
            if current_version < min_version:
                is_force_update = True
                update_required = True
                update_message = force_update_message
            else:
                # If current version meets minimum requirements, check against latest version
                if current_version < latest_version:
                    # Check major version for force update
                    if current_version[0] < latest_version[0]:
                        is_force_update = True
                        update_required = True
                        update_message = force_update_message
                    # Check minor and patch versions for regular update
                    elif current_version[1] < latest_version[1] or current_version[2] < latest_version[2]:
                        update_required = True
                else:
                    update_message = 'You are already using the latest version.'

            response_data = {
                'latest_version': version_data.get('latest_version', '0.0.0'),                
                'update_required': update_required,
                'is_force_update': is_force_update,
                'update_message': update_message,
                'app_url': version_data.get('app_url', '')
            }

            return ApiResponse.success(data=response_data)

        except Exception as exception:
            import traceback; 
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"
            
            return ApiResponse.internal_server_error(data={'error': 'Something went wrong.', 'exception': str(exception)}, traceback_info=traceback_info, exception_class=exception_class, exception_info=exception_info)


class FrontendMiddleWareProxy(APIView):
    permission_classes: list = []
    authentication_classes: list = []
    serializer_class = FrontendMiddleWareProxySerializer

    @extend_schema(
        tags=["Version & System API"],
        description='Frontend Logging',
        summary="Frontend Logging",
        request=FrontendMiddleWareProxySerializer,
        parameters=[FrontendMiddleWareProxyQPSerializer]
    )
    def post(self, request, **kwargs):
        trigger_logging(request)
        return ApiResponse.success(data={"success": True})
        # return Response({"success": True}, status=HTTP_200_OK)
