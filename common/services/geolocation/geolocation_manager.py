
import requests
from django.conf import settings

class GeolocationServiceManager:
    def __init__(self, api_key=settings.GEOLOCATION_MAP_API_KEY):
        self.api_key = api_key
    
    def get_geolocation(self, city, state, country, pincode):
        """
        Fetch geolocation (latitude and longitude) from Google Geolocation API.
        
        Args:
        - city (str): City name
        - state (str): State name
        - country (str): Country name
        - pincode (str): Pincode
        
        Returns:
        - dict: {'latitude': latitude, 'longitude': longitude} if successful, None otherwise
        """
        url = f'https://maps.googleapis.com/maps/api/geocode/json?address={city},{state},{country},{pincode}&key={self.api_key}'
        
        try:
            response = requests.get(url)
            data = response.json()
            
            if data['status'] == 'OK':
                location_data = data['results'][0]['geometry']['location']
                display_name = data['results'][0]['formatted_address']
                return {'display_name': display_name, 'latitude': location_data['lat'], 'longitude': location_data['lng']}
            else:
                return None
        except Exception as e:
            print(f"Error fetching geolocation: {e}")
            return None
