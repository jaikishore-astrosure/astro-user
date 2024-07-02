import base64
import requests
from django.conf import settings


class AstroApiClient:
    def __init__(self, version="v1"):
        self.base_url = settings.ASTRO_BASE_URL
        self.base_url = f"{self.base_url}/{version}"
        self.api_key = f"Basic {base64.b64encode(f'{settings.ASTRO_USER_ID}:{settings.ASTRO_API_KEY}'.encode()).decode()}"
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": self.api_key if self.api_key else None,
        }

    def get(self, endpoint, params=None):
        url = f"{self.base_url}/{endpoint}"
        print('self.headers: ', self.headers)
        response = requests.get(url, headers=self.headers, params=params)
        return self._handle_response(response)

    def post(self, endpoint, data=None):
        url = f"{self.base_url}/{endpoint}"
        response = requests.post(url, headers=self.headers, json=data)
        return self._handle_response(response)

    def put(self, endpoint, data=None):
        url = f"{self.base_url}/{endpoint}"
        response = requests.put(url, headers=self.headers, json=data)
        return self._handle_response(response)

    def delete(self, endpoint, data=None):
        url = f"{self.base_url}/{endpoint}"
        response = requests.delete(url, headers=self.headers, json=data)
        return self._handle_response(response)

    def _handle_response(self, response):
        if response.status_code in range(200, 299):
            return response, True
        else:
            return response, False
