from django.core.cache import cache
import requests

class CacheServiceManager:
    def __init__(self, timeout=3600):
        self.timeout = timeout

    def set_cache(self, key, value):
        cache.set(key, value, self.timeout)

    def get_cache(self, key):
        return cache.get(key)

    def delete_cache(self, key):
        cache.delete(key)

    def refresh_cache(self, key, api_url):
        response = requests.get(api_url).json()
        self.set_cache(key, response)
        return response

    def update_cache(self, key, value):
        self.set_cache(key, value)
