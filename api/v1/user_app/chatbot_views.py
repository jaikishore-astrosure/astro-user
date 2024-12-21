from django.utils.translation import gettext as _
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from common.services import (
    MongoDBServiceManager, 
)

from common import (
    CustomTokenAuthentication, 
    UserPermission, 
)

from common.validators import ValidationHelper
from config import MongoDBCollections
from common.utils import ApiResponse

# from common.decorators import log_execution_time

import logging
logger = logging.getLogger(__name__)

from rest_framework import serializers


class RequestChatBotResponseFlagAsInappropriateSerializer(serializers.Serializer):
    profile_id = serializers.CharField(required=False)
    session_id = serializers.CharField(required=False)
    question_id = serializers.CharField(required=False)
    question = serializers.CharField(required=False)
    answer = serializers.CharField(required=False)


class ChatBotResponseFlagAsInappropriateSerializer(serializers.Serializer):
    message = serializers.CharField(required=True)


class ChatbotCommonResponseSerializer(serializers.Serializer):
    status_code = serializers.IntegerField(read_only=True, help_text="The status code of the response")
    success = serializers.BooleanField(read_only=True, help_text="Indicates if the request was successful")
    message = serializers.CharField(read_only=True, help_text="A message providing additional information about the response")
    body = serializers.JSONField(default=dict, help_text="The detailed body of the response")


class ResponseChatBotResponseFlagAsInappropriateSerializer(ChatbotCommonResponseSerializer):
    body = ChatBotResponseFlagAsInappropriateSerializer()


# Create your views here.
class ChatBotResponseFlagAsInappropriateView(APIView):
    """
    API view to flag a chatbot response as inappropriate.
    """
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]
    serializer_class = RequestChatBotResponseFlagAsInappropriateSerializer

    @extend_schema(
        tags=["Chatbot APIs"],
        description="API to report a chatbot response as inappropriate.",
        summary="Flag Chatbot Response as Inappropriate",
        responses=ResponseChatBotResponseFlagAsInappropriateSerializer
    )
    def post(self, request, *args, **kwargs):
        """
        Handles POST requests to flag a chatbot response as inappropriate.

        Returns:
        - Success response if the report is saved.
        - Raises an exception in case of errors.
        """
        try:
            # Extract payload and initialize MongoDB service
            request_payload = request.data
            
            if 'session_id' not in request_payload or not request_payload.get('session_id'):
                return ApiResponse.error(
                    data={'error': 'Session ID not provided', 'message': 'Please provide a valid session ID.'},
                    message='Please provide a valid session ID.'
                )
            
            if 'question' not in request_payload or not request_payload.get('question'):
                return ApiResponse.error(
                    data={'error': 'Question not provided', 'message': 'Please provide a question.'},
                    message='Please provide a question.'
                )
                
            if 'answer' not in request_payload or not request_payload.get('answer'):
                return ApiResponse.error(
                    data={'error': 'Answer not provided', 'message': 'Please provide a answer.'},
                    message='Please provide a answer.'
                )
            
            if not ValidationHelper.validate_object_id(object_id=request_payload.get('profile_id', '')):
                return ApiResponse.error(
                    data={"error": "Invalid profile ID", 'message': 'Please provide a valid profile ID.'}, 
                    message="Please provide a valid profile ID.")
            
            mongodb_service_manager = MongoDBServiceManager()

            # Save report to the appropriate collection
            result = mongodb_service_manager.create_document(
                collection_name=MongoDBCollections.CHATBOT_RESPONSE_REPORTS_AS_INAPPROPRIATE_COLLECTION,
                document=request_payload,
            )
            print("Report successfully saved:", result)

            return ApiResponse.success(data={"message": "Report logged. We'll review it shortly."})

        except Exception as e:
            self.log_exception(e)
            raise e

        # finally:
        #     self.disconnect_mongodb_service(mongodb_service_manager)

    @staticmethod
    def log_exception(exception):
        """
        Logs detailed exception information.
        """
        import traceback

        traceback_info = traceback.format_exc()
        print("Traceback Info:", traceback_info)
        print("Exception Class:", exception.__class__.__name__)
        print("Exception Info:", exception)

    @staticmethod
    def disconnect_mongodb_service(mongodb_service_manager):
        """
        Ensures the MongoDB service is properly disconnected.
        """
        try:
            mongodb_service_manager.disconnect()
        except Exception as disconnect_exception:
            print("Error while disconnecting MongoDB service:", disconnect_exception)
            pass
