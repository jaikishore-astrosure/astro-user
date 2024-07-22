from common.services import AstrologyApiClient

def get_advanced_panchang(data, default_language='en'):
    api_client = AstrologyApiClient()
    api_client.headers.update({"Accept-Language": default_language})
    
    api_url = 'advanced_panchang'
    
    response, success = api_client.post(api_url, data=data)
    return response, success

def get_basic_panchang(data,  default_language='en'):
    api_client = AstrologyApiClient()
    api_client.headers.update({"Accept-Language": default_language})
    
    api_url = 'basic_panchang'
    
    response, success = api_client.post(api_url, data=data)
    
    # response_data = response.json()
    
    # nakshatra = response_data.get('nakshatra')
    return response, success