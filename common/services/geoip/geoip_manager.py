from django.conf import settings
from geoip2 import (
    webservice as geoip_webservice, 
    database as geoip_database, 
    errors as geoip_errors
)
import pytz
from datetime import datetime

class GeoIPServiceManager:
    """
    GeoIPServiceManager class handles the initialization and utilization of 
    GeoIP services using the MaxMind GeoIP2 library.
    """

    def __init__(self):
        """
        Initialize the GeoIPServiceManager instance by setting up account ID, 
        license key, host, client, and reader. Raises a ValueError if account 
        ID or license key is not set.
        """
        try:
            # Get MaxMind account ID from settings
            self.account_id = settings.MAXMIND_ACCOUNT_ID
            # Get MaxMind license key from settings
            self.license_key = settings.MAXMIND_LICENSE_KEY
            # Get MaxMind host from settings
            self.host = settings.MAXMIND_HOST
            # Initialize client to None
            self.client = None
            # Initialize reader to None
            self.reader = None
            
            # Check if account ID and license key are set
            if not self.account_id or not self.license_key:
                # Raise error if either is not set
                raise ValueError("MaxMind account ID and license key must be set in environment variables")
            
        except Exception as e:
            # Print error message if exception occurs
            print(f"Error initializing GeoIPService: {e}")
            # Set client to None on error
            self.client = None
    
    def get_client_ip(self, request):
        """
        Extract the client's IP address from the request object.
        
        :param request: Django request object
        :return: Client's IP address
        """
        # Get the 'HTTP_X_FORWARDED_FOR' header from the request
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            # If present, use the first IP in the list
            ip = x_forwarded_for.split(',')[0]
        else:
            # Otherwise, use the remote address
            ip = request.META.get('REMOTE_ADDR')
        return ip
    
    def get_utc_offset(self, timezone):

        try:
            # Get the timezone object for ie. Asia/Kolkata
            tz = pytz.timezone(timezone)

            # Get the current UTC offset for ie. Asia/Kolkata
            now = datetime.now()
            utc_offset_td = tz.utcoffset(now)

            # Calculate the UTC offset in hours and minutes
            total_seconds = utc_offset_td.total_seconds()
            hours = int(total_seconds // 3600)
            minutes = int((total_seconds % 3600) // 60)

            # Determine the sign of the offset
            sign = '+' if hours >= 0 else '-'
            hours = abs(hours)

            # Format the UTC offset as a string
            utc_offset_str = f"{sign}{hours:02d}:{minutes:02d}"

            return utc_offset_str
        except Exception as e:
            print('e get_utc_offset: ', e)
            return None
        
    def get_client(self):
        """
        Initialize the GeoIP2 webservice client using the account ID and license key.
        """
        # Create a GeoIP2 webservice client
        self.client = geoip_webservice.Client(self.account_id, self.license_key, host=self.host)
    
    def get_reader(self):
        """
        Initialize the GeoIP2 database reader for local GeoIP2 database lookups.
        """
        # Create a GeoIP2 database reader
        self.reader = geoip_database.Reader('./GeoLite2-City.mmdb')

    def get_location(self, ip_address):
        """
        Retrieve location information for a given IP address using the GeoIP2 webservice.
        
        :param ip_address: IP address to lookup
        :return: Tuple with success status and location data or None
        """
        # Initialize the GeoIP2 webservice client
        self.get_client()
        
        # Check if client is initialized
        if not self.client:
            return False, None
        try:
            # Get the location information using the client
            response = self.client.city(ip_address)
            # Prepare and return the location data
            return self.prepare_response(response)
        except geoip_errors.AddressNotFoundError as ep:
            # Handle case where the IP address is not found
            print(f"==>> AddressNotFoundError: {ep}")
            return False, None
        except Exception as e:
            # Handle other exceptions
            print(f"Error fetching location for IP {ip_address}: {e}")
            return False, None
        finally:
            # Ensure the client is closed
            self.close()

    def get_location_from_mmdb(self, ip_address):
        """
        Retrieve location information for a given IP address using the local GeoIP2 database.
        
        :param ip_address: IP address to lookup
        :return: Tuple with success status and location data or None
        """
        try:
            # Initialize the GeoIP2 database reader
            self.get_reader()
            
            # Get the location information using the reader
            response = self.reader.city(ip_address)
            
            # Prepare and return the location data
            return self.prepare_response(response)
        
        except geoip_errors.AddressNotFoundError:
            # Handle case where the IP address is not found
            return False, None
        except Exception as e:
            # Handle other exceptions
            print(f"Error fetching location for IP {ip_address}: {e}")
            return False, None
        finally:
            # Ensure the reader is closed
            self.close()

    def prepare_response(self, response):
        """
        Prepare the location data response from the GeoIP2 response object.
        
        :param response: GeoIP2 response object
        :return: Tuple with success status and location data dictionary
        """
        print('response: ', response)
        try:
            # Extract location data from the response object
            timezone = response.location.time_zone
            utc_offset = self.get_utc_offset(timezone)
            
            location_data = {
                'country': response.country.name,
                'country_code': response.country.iso_code,
                'region': response.subdivisions.most_specific.name,
                'city': response.city.name,
                'latitude': response.location.latitude,
                'longitude': response.location.longitude,
                'timezone': timezone,
                'postal_code': response.postal.code,
                'utc_offset': utc_offset
            }
            # Return success status and location data
            return True, location_data
        except Exception as e:
            # Handle exceptions during response preparation
            print(f"Error preparing response : {e}")
            return False, None
        
    def close(self):
        """
        Close the GeoIP2 client and reader if they are initialized.
        """
        # Close the GeoIP2 client if it is initialized
        if self.client:
            try:
                self.client.close()
            except Exception as e:
                # Handle exceptions during client closure
                print(f"Error closing GeoIPService: {e}")
                
        # Close the GeoIP2 reader if it is initialized
        if self.reader:
            try:
                self.reader.close()
            except Exception as e:
                # Handle exceptions during reader closure
                print(f"Error closing GeoIPService: {e}")

# # # Usage example (not to be included in the service file itself):
# geoip_service = GeoIPServiceManager()
# location = geoip_service.get_location('106.221.200.120')
# if location:
#     print(location)
# geoip_service.close()
