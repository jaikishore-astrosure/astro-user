from common.services import AstrologyApiClient
from django.conf import settings

def get_advanced_panchang(data, default_language='en'):
    api_client = AstrologyApiClient()
    api_client.headers.update({"Accept-Language": default_language})
    
    api_url = 'advanced_panchang'
    
    response, success = api_client.post(api_url, data=data)
    return response, success

def get_basic_panchang(data,  default_language='en'):
    base_url = f"{settings.ASTROSURE_API_BASE_URL}/{settings.ASTROSURE_API_INDIAN_ASTROLOGY_TYPE}"
    api_client = AstrologyApiClient(base_url=base_url,provider=settings.ASTROSURE_PROVIDER)
    api_client.headers.update({"Accept-Language": default_language})
    
    api_url = 'basic-panchang/'
    
    response, success = api_client.post(api_url, data=data)
    
    # response_data = response.json()
    
    # nakshatra = response_data.get('nakshatra')
    print(f"==>> response: {response}")
    return response, success