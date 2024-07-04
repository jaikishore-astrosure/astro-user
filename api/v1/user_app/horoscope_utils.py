from common.utils.horoscope_utils import AstroApiClient

def get_advanced_panchang(data, default_language='en'):
    api_client = AstroApiClient()
    api_client.headers.update({"Accept-Language": default_language})
    
    api_url = 'advanced_panchang'
    
    response, success = api_client.post(api_url, data=data)
    return response, success
