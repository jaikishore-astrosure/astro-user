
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

    def get_autocomplete_location(self, query, language="en"):
        """
        Fetch autocomplete location suggestions from Google Places API.
        
        This method sends a request to the Google Places API to get location
        suggestions based on the input query. The suggestions include display names
        and place IDs of locations.

        Args:
        - query (str): The input string to search for location suggestions.
        - language (str, optional): The language code for the results. Defaults to "en".

        Returns:
        - tuple: A tuple containing a boolean indicating success status and a list of
        location data or an error message. The list contains dictionaries with 'display_name'
        and 'place_id' if successful. If no results are found, an empty list is returned.
        In case of an error, an error message with exception details is returned.
        """
        url = f'https://maps.googleapis.com/maps/api/place/autocomplete/json?input={query}&types=geocode&key={self.api_key}'
        headers = {
            'Accept': 'application/json',
            'Accept-Language': f'{language}'
        }
        try:
            response = requests.get(url, headers=headers)   
            data = response.json()
            
            location_data = []
            if data['status'] == 'OK':
                location_predictions_data = data.get('predictions', [])
                for location_prediction in location_predictions_data:
                    description = location_prediction.get('description', '')
                    place_id = location_prediction.get('place_id', '')
                    
                    location_data.append({
                        'display_name': description, 
                        'place_id': place_id
                    })
                    
                    # "terms":[
                    #     { "offset": 0, "value": "Paris" },
                    #     { "offset": 7, "value": "KY" },
                    #     { "offset": 11, "value": "USA" },
                    # ]
                    
                return True, location_data
            elif data['status'] == 'ZERO_RESULTS':
                return True, []
            else:
                return False, []
        except Exception as exception:
            print(f"Error fetching geolocation: {exception}")
            import traceback; 
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            print('traceback_info: ', traceback_info)
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"
            print('exception_class: ', exception_class)
            print('exception_info: ', exception_info)
            return False, {"error": "Failed to fetch geolocation data", 'exception': str(exception)}
        
    def get_place_details_location(self, place_id):
        """
        Fetch autocomplete location suggestions from Google Places API.
        
        This method sends a request to the Google Places API to get location
        suggestions based on the input query. The suggestions include display names
        and place IDs of locations.

        Args:
        - query (str): The input string to search for location suggestions.
        - language (str, optional): The language code for the results. Defaults to "en".

        Returns:
        - tuple: A tuple containing a boolean indicating success status and a list of
        location data or an error message. The list contains dictionaries with 'display_name'
        and 'place_id' if successful. If no results are found, an empty list is returned.
        In case of an error, an error message with exception details is returned.
        """
        url = f'https://maps.googleapis.com/maps/api/place/details/json?place_id={place_id}&key={self.api_key}'
        
        try:
            response = requests.get(url)
            data = response.json()
            
            location_data = {}
            if data['status'] == 'OK':
                place_details_data = data.get('result', {})
                geometry_location_obj = place_details_data.get('geometry', {}).get('location', {})
                
                utc_offset = place_details_data.get('utc_offset', 0)
                                
                location_data = {
                    'latitude': geometry_location_obj.get('lat'), 
                    'longitude': geometry_location_obj.get('lng'),
                    'offset': self.find_offset(utc_offset),
                    'utc_offset': utc_offset / 60
                }
                
                return True, location_data
            elif data['status'] == 'ZERO_RESULTS':
                return True, []
            else:
                return False, []
        except Exception as exception:
            print(f"Error fetching geolocation: {exception}")
            import traceback; 
            # Get the full error string, including the traceback
            traceback_info = traceback.format_exc()
            print('traceback_info: ', traceback_info)
            exception_class, exception_info = f"{exception.__class__.__name__}", f"{exception}"
            print('exception_class: ', exception_class)
            print('exception_info: ', exception_info)
            return False, {"error": "Failed to fetch geolocation data", 'exception': str(exception)}
    
    # def find_offset(self, utc_offset):
    #     suffix = "+" if utc_offset >= 0 else "-"

    #     int_utc_offset = int(f'{utc_offset}'[1:]) if suffix == "-" else utc_offset

    #     if int_utc_offset == 0:
    #         offset = int_utc_offset
            
    #     elif int_utc_offset <= 59:
    #         offset = f"{suffix}{0:02d}:{int_utc_offset:02d}"

    #     elif int_utc_offset == 60:
    #         offset = f"{suffix}{1:02d}:{0:02d}"
    #     else:
    #         count = 0
    #         remain_value = 0
    #         while True:
    #             int_utc_offset = int_utc_offset - 60
    #             count += 1
                
    #             if int_utc_offset <= 59:
    #                 remain_value = int_utc_offset
    #                 break
    #         offset = f"{suffix}{count:02d}:{remain_value:02d}"
            
    #     return offset

    def find_offset(self, utc_offset):
        suffix = "+" if utc_offset >= 0 else "-"
        int_utc_offset = abs(utc_offset)

        hours = int_utc_offset // 60
        minutes = int_utc_offset % 60

        # Special case for zero offset
        if hours == 0 and minutes == 0:
            return "00:00"

        return f"{suffix}{hours:02d}:{minutes:02d}"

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
                
                # location_from_coordinates = self.get_location_from_coordinates(lat, lng)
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