from rest_framework.views import APIView
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema, OpenApiResponse

from rest_framework.response import Response
from rest_framework.status import (
    HTTP_200_OK,
    HTTP_400_BAD_REQUEST,
    HTTP_401_UNAUTHORIZED,
    HTTP_403_FORBIDDEN,
)

from apps.version.models import Version

from .serializers import VersionCheckSerializer, VersionResponseSerializer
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


class AppAPIVersionView(APIView):
    permission_classes = []
    authentication_classes = []
    serializer_class = VersionCheckSerializer

    @extend_schema(
        tags=["Version & System API"],
        description='Available App Versioning API',
        summary="Version API",
        parameters=[VersionCheckSerializer],
        responses={
            HTTP_200_OK: VersionResponseSerializer,
            HTTP_400_BAD_REQUEST: OpenApiResponse(response=None,  description='BAD REQUEST'),
            HTTP_401_UNAUTHORIZED: OpenApiResponse(response=None,  description='UNAUTHORIZED'),
            HTTP_403_FORBIDDEN: OpenApiResponse(response=None,  description='FORBIDDEN'),
        }
    )
    def get(self, request, **kwargs):
        '''
        APP Version Check
        parameters:
        device_type: <str> ["android", "ios"]
        app_version: <str> "0.0.1"
        '''
        payload = request.query_params

        response_data = {
            "versionCompatible": False,
            "updateAvailable": False
        }

        version_objects = Version.objects.all()

        latest_version_object = version_objects.filter(device_type=payload['device_type'], app_version=payload['app_version'])
        if latest_version_object.exists():
            latest_version_object = latest_version_object.first()
            response_data["versionCompatible"] = latest_version_object.is_active

        latest_version_object = version_objects.filter(device_type=payload['device_type'], app_version__gt=payload['app_version'], is_active=True)
        if latest_version_object.exists():
            latest_version_object = latest_version_object.first()
            response_data["updateAvailable"] = latest_version_object.is_active

        return Response(response_data, status=HTTP_200_OK)

