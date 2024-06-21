from rest_framework.views import APIView
from django.shortcuts import render
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny



class TermsAndConditionsView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = None
    
    @extend_schema(
        tags=["Social Legal Pages URLs"],
        description="",
        summary="",
    )
    def get(self, request, *args, **kwargs):
        return render(request, 'legal_pages_app/terms_and_conditions.html')

class PrivacyPolicyView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = None
    
    @extend_schema(
        tags=["Social Legal Pages URLs"],
        description="",
        summary="",
    )
    def get(self, request, *args, **kwargs):
        return render(request, 'legal_pages_app/privacy_policy.html')

class DeletionPolicyView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = None
    
    @extend_schema(
        tags=["Social Legal Pages URLs"],
        description="",
        summary="",
    )
    def get(self, request, *args, **kwargs):
        return render(request, 'legal_pages_app/deletion_policy.html')

class DataUsageView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = None
    
    @extend_schema(
        tags=["Social Legal Pages URLs"],
        description="",
        summary="",
    )
    def get(self, request, *args, **kwargs):
        return render(request, 'legal_pages_app/data_usage.html')
