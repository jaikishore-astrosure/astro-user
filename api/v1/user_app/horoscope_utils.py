from common.services import AstrologyApiClient
from django.conf import settings

def get_advanced_panchang(data, default_language='en'):
    api_client = AstrologyApiClient()
    api_client.headers.update({"Accept-Language": default_language})
    
    api_url = 'advanced_panchang'
    
    response, success = api_client.post(api_url, data=data)
    return response, success

def get_basic_panchang(data,  default_language='en'):
    # base_url = f"{settings.ASTROSURE_API_BASE_URL}/{settings.ASTROSURE_API_INDIAN_ASTROLOGY_TYPE}"
    # api_client = AstrologyApiClient(base_url=base_url,provider=settings.ASTROSURE_PROVIDER)
    # api_client.headers.update({"Accept-Language": default_language})
    # last_exception = None

    # # Try up to 2 times for horo_chart_image API
    # for _ in range(2):
    #     try:
    #         response, success = api_client.post("basic-panchang/", data=data)
    #         if success:
    #             return response, success
    #     except Exception as e:
    #         last_exception = e
    #         print('last_exception: ', last_exception)

    # If still failed, try the previous API (horo_chart)
    try:
        fallback_client = AstrologyApiClient()
        fallback_client.headers.update({"Accept-Language": default_language})
        response, success = fallback_client.post("basic_panchang/", data=data)
        return response, success
    except Exception as e:
        # If all attempts fail, return None and False, or optionally log the error
        last_exception = e
        print('last_exception: ', last_exception)
    return None, False

