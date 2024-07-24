from django.conf import settings

from rest_framework.views import APIView
from django.http import HttpResponseBadRequest
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from drf_spectacular.utils import extend_schema

from ..serializers import FacebookCallbackSerializer, FacebookDataDeletionSerializer

from common.services import MongoDBServiceManager
from config import MongoDBCollections
from common.utils.mongo_utils import deactivate_user

import json
import base64
import hmac
import hashlib
import logging


# Setting up logging
logger = logging.getLogger(__name__)


# Create your views here.


@method_decorator(csrf_exempt, name='dispatch')
class FacebookCallbackView(APIView):
    """
    Handle the Facebook callback URL for data deletion requests.

    Expects a POST request with a 'signed_request' parameter. Validates the
    signed request and responds with a status URL and confirmation code for
    the data deletion request.
    """
    
    # No authentication or permission classes needed
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = FacebookCallbackSerializer
    
    @extend_schema(
        tags=["Social Callback APIs"],
        description="""
            This API endpoint handles the callback requests from Facebook for data deletion.

            It expects a POST request containing a 'signed_request' parameter. The signed request is validated
            to ensure it comes from Facebook, using the app's secret key. If the signed request is valid, the 
            endpoint responds with a JSON object containing a status URL and a unique confirmation code for 
            tracking the data deletion request.

            The steps involved are:
            1. Validate the signed request using HMAC and the app secret.
            2. Extract the user ID from the validated request.
            3. Generate a status URL and confirmation code for tracking the deletion.
            4. Return the status URL and confirmation code as a JSON response.

            This logic can be extended to support callback URLs from other social login services like Instagram and Twitter.
        """,
        summary="Handle Facebook data deletion callback requests",
    )
    def post(self, request, *args, **kwargs):
        try:
            response = Response()
            
            # Extract signed_request from the POST data
            signed_request = request.data.get('signed_request', '')
            if not signed_request:
                return HttpResponseBadRequest('Missing signed_request parameter.')

            # Parse the signed request
            data = self.parse_signed_request(signed_request)
            if not data:
                return HttpResponseBadRequest('Invalid signed_request.')

            # Extract user_id from the parsed data
            user_id = data.get('user_id')
            if not user_id:
                return HttpResponseBadRequest('Missing user_id in signed_request.')

            user_collection = MongoDBCollections.USER_COLLECTION
            
            mongodb_service_manager_object = MongoDBServiceManager()
            result = mongodb_service_manager_object.read_document(collection_name=user_collection, query={'social_user_id': user_id})
            
            if not result:
                return HttpResponseBadRequest('Invalid user_id.')
            
            _id = str(result.get('_id'))
            
            # Start data deletion process
            status_url = f'{settings.BACKEND_DOMAIN_URL}/facebook/deletion?id={_id}'  # URL to track the deletion
            confirmation_code = _id  # Unique code for the deletion request

            # Prepare response data
            response_data = {
                'url': status_url,
                'confirmation_code': confirmation_code
            }
            response.data = response_data
            response.status_code = 200

            # Return the response as JSON
            return response
        
        except Exception as e:
            # Log any unexpected errors
            logger.error(f'Error processing Facebook callback: {e}')
            return HttpResponseBadRequest('An error occurred while processing the request.')
        finally:
            mongodb_service_manager_object

    def parse_signed_request(self, signed_request):
        """
        Parse the signed request from Facebook.

        Args:
            signed_request (str): The signed request string.

        Returns:
            dict: The parsed data if the signature is valid.
            None: If the signature is invalid or an error occurs.
        """
        try:
            # Split the signed request into signature and payload
            encoded_sig, payload = signed_request.split('.', 1)

            # Decode the data
            sig = self.base64_url_decode(encoded_sig)
            data = json.loads(self.base64_url_decode(payload))

            # Secret key from Facebook App settings
            secret = settings.FACEBOOK_APP_SECRET_KEY # "appsecret"  # Use your app secret here

            # Confirm the signature
            expected_sig = hmac.new(secret.encode(), msg=payload.encode(), digestmod=hashlib.sha256).digest()
            if sig != expected_sig:
                logger.error('Bad Signed JSON signature!')
                return None

            return data

        except Exception as e:
            # Log any errors during parsing
            logger.error(f'Error parsing signed request: {e}')
            return None

    def base64_url_decode(self, input):
        """
        Decode a base64 URL-encoded string.

        Args:
            input (str): The base64 URL-encoded string.

        Returns:
            bytes: The decoded byte string.
        """
        # Decode the base64 URL-encoded string to standard base64 string
        return base64.b64decode(input.replace('-', '+').replace('_', '/'))


@method_decorator(csrf_exempt, name='dispatch')
class FacebookDataDeletionView(APIView):
    """
    API View to handle Facebook data deletion requests.
    
    This view expects a GET request with a query parameter 'id' representing the user ID.
    If the 'id' parameter is present, it deactivates the user and returns a success message.
    If the 'id' parameter is missing, it returns a bad request error.
    """

    # No authentication or permission classes needed
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = None
    
    @extend_schema(
        tags=["Social Data Deletion APIs"],
        description="This API endpoint handles the deletion of user data based on the Facebook data deletion request.",
        summary="Handle Facebook data deletion requests",
        parameters=[FacebookDataDeletionSerializer]
    )
    def get(self, request, *args, **kwargs):
        """
        Handle GET requests to delete user data.

        This method expects a query parameter 'id' which is the user ID. It deactivates the user
        corresponding to the given ID and returns a JSON response indicating success. If the 'id'
        parameter is missing, it returns a bad request error.
        
        Args:
            request: The HTTP request object.
            *args: Additional positional arguments.
            **kwargs: Additional keyword arguments.

        Returns:
            JsonResponse: A JSON response indicating the result of the data deletion request.
        """
        try:
            response = Response()
            
            # Extract the 'id' query parameter
            user_id = request.query_params.get('id', None)

            # Check if 'id' parameter is missing
            if not user_id:
                return HttpResponseBadRequest('Missing id parameter.')

            # Deactivate the user with the given ID
            success, message = deactivate_user(user_id)
            if success:
                # Prepare response data indicating success
                response_data = {
                    'status': True,
                    'message': "User successfully deleted"
                }
                response.data = response_data
                response.status_code = 200
            else:
                # Prepare response data indicating success
                response_data = {
                    'status': False,
                    'message': message
                }
                response.data = response_data
                response.status_code = 404

            # Return the response as JSON
            return response
        
        except Exception as e:
            # Log any unexpected errors
            logger.error(f'Error processing Facebook callback: {e}')
            return HttpResponseBadRequest('An error occurred while processing the request.')
