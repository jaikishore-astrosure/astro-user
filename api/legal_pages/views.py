from django.shortcuts import render
from rest_framework.views import APIView

# Create your views here.

def terms_and_conditions(request):
    return render(request, 'legal_pages/terms_and_conditions.html')

def privacy_policy(request):
    return render(request, 'legal_pages/privacy_policy.html')

def deletion_policy(request):
    return render(request, 'legal_pages/deletion_policy.html')

def data_usage(request):
    return render(request, 'legal_pages/data_usage.html')


class DataDeletion(APIView):
    
    pass
    
