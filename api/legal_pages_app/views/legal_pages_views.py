from django.shortcuts import render

# Create your views here.

def terms_and_conditions(request):
    return render(request, 'legal_pages_app/terms_and_conditions.html')

def privacy_policy(request):
    return render(request, 'legal_pages_app/privacy_policy.html')

def deletion_policy(request):
    return render(request, 'legal_pages_app/deletion_policy.html')

def data_usage(request):
    return render(request, 'legal_pages_app/data_usage.html')

