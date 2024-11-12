
import requests
from django.conf import settings
import time

class GeolocationServiceManager:
    def __init__(self, api_key=settings.GEOLOCATION_MAP_API_KEY):
        self.api_key = api_key
    
    def convert_offset_to_hhmm(self, offset):
        # Determine if the offset is positive or negative
        sign = '+' if offset >= 0 else '-'
        
        # Get the absolute value of the offset
        offset_abs = abs(offset)
        
        # Extract hours and minutes
        hours = int(offset_abs)
        minutes = int((offset_abs - hours) * 60)
        
        # Format hours and minutes into HH:MM
        formatted_offset = f"{sign}{hours:02d}:{minutes:02d}"
        return formatted_offset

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
            print('data: ', data)
            
            if data['status'] == 'OK':
                location_data = data['results'][0]['geometry']['location']
                display_name = data['results'][0]['formatted_address']
                lat = location_data['lat']
                lng = location_data['lng']
                
                location_from_coordinates = self.get_location_from_coordinates(lat, lng)
                timezone_info = self.get_timezone(lat, lng)
                
                return {'display_name': display_name, 'latitude': lat, 'longitude': lng, 'offset': timezone_info.get('offset'), 'utc_offset': timezone_info.get('utc_offset'), 'timezone': timezone_info.get('timezone')}
            else:
                return {}
        except Exception as e:
            print(f"Error fetching geolocation: {e}")
            return {}

    def get_timezone(self, lat, lng):
        try:
            
            # Step 2: Use the Timezone API to get the timezone
            timestamp = int(time.time())  # Current timestamp

            timezone_url = f"https://maps.googleapis.com/maps/api/timezone/json?location={lat},{lng}&timestamp={timestamp}&key={self.api_key}"
            
            timezone_response = requests.get(timezone_url)
            timezone_data = timezone_response.json()
            print('timezone_data: ', timezone_data)

            if timezone_data['status'] == 'OK':
                # Extracting the timezone information
                timezone_id = timezone_data['timeZoneId']
                print('timezone_id: ', timezone_id)
                timezone_name = timezone_data['timeZoneName']
                print('timezone_name: ', timezone_name)
                raw_offset = timezone_data['rawOffset']  # Standard time offset (in seconds)
                dst_offset = timezone_data['dstOffset']  # Daylight saving time offset (in seconds)

                # Total offset = raw offset + daylight saving offset
                total_offset = raw_offset + dst_offset

                # Convert offset from seconds to hours
                utc_offset = total_offset / 3600
                
                offset = self.convert_offset_to_hhmm(utc_offset)
                
                return {'offset': offset, 'utc_offset': utc_offset, 'timezone': timezone_id}
        except Exception as e:
            print(f"Error fetching timezone: {e}")
            return {}
        
    def get_location_from_coordinates(self, lat, lng):
        """
        Retrieve city, state, and country information from latitude and longitude.
        
        Args:
        - lat (float): Latitude of the location
        - lng (float): Longitude of the location
        
        Returns:
        - dict: {'city': city, 'state': state, 'country': country} if successful, None otherwise
        """
        url = f'https://maps.googleapis.com/maps/api/geocode/json?latlng={lat},{lng}&key={self.api_key}'
        
        try:
            response = requests.get(url)
            data = response.json()
            
            if data['status'] == 'OK':
                address_components = data['results'][0]['address_components']
                
                # Initialize variables for city, state, and country
                city, state, country = None, None, None
                
                # Loop through address components to find relevant information
                for component in address_components:
                    if 'locality' in component['types']:
                        city = component['long_name']
                    elif 'administrative_area_level_1' in component['types']:
                        state = component['long_name']
                    elif 'country' in component['types']:
                        country = component['long_name']
                
                return {'city': city, 'state': state, 'country': country}
            else:
                return {}
        except Exception as e:
            print(f"Error fetching location from coordinates: {e}")
            return {}