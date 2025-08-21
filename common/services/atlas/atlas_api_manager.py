import os
import base64
import logging
import requests
from requests.auth import HTTPDigestAuth

logger = logging.getLogger(__name__)

# # Combine all keys into a single string separated by '|', then encode with base64
# # Example: "ATLAS_GROUP_ID|ATLAS_PUBLIC_KEY|ATLAS_PRIVATE_KEY"
# ATLAS_COMBINED_KEY = "674429ac3e9034033c2579c4|gqdkwjuk|9aec4d1e-7504-4acd-98b1-53d573b84223"
# ATLAS_COMBINED_KEY_B64 = base64.b64encode(ATLAS_COMBINED_KEY.encode("utf-8")).decode("utf-8")

# # Njc0NDI5YWMzZTkwMzQwMzNjMjU3OWM0fGdxZGt3anVrfDlhZWM0ZDFlLTc1MDQtNGFjZC05OGIxLTUzZDU3M2I4NDIyMw==

class AtlasIPAccessManager:
    """
    A service class to specifically manage IP access list interactions with the MongoDB Atlas Admin API.
    """
    def __init__(self):
        self.atlas_secret_key = os.environ.get("ATLAS_SECRET_KEY")
        if not isinstance(self.atlas_secret_key, str) or not self.atlas_secret_key:
            raise ValueError("ATLAS_SECRET_KEY is not set or is invalid in environment variables.")
        
        self.group_id, self.public_key, self.private_key = self.decode_atlas_keys(self.atlas_secret_key)
        
        if not isinstance(self.group_id, str) or \
           not isinstance(self.public_key, str) or \
           not isinstance(self.private_key, str):
            raise ValueError("ATLAS_CONFIG is not fully configured in Django settings.")

        self.base_url = f"https://cloud.mongodb.com/api/atlas/v2/groups/{self.group_id}"
        self.auth = HTTPDigestAuth(self.public_key, self.private_key)
        self.headers = {
            "Accept": "application/vnd.atlas.2025-01-01+json",
            "Content-Type": "application/json"
        }

    def decode_atlas_keys(self, b64_string):
        """
        Decodes the base64-encoded Atlas key string and splits it into its components.
        Returns (group_id, public_key, private_key)
        """
        decoded = base64.b64decode(b64_string.encode("utf-8")).decode("utf-8")
        parts = decoded.split("|")
        if len(parts) != 3:
            raise ValueError("Decoded Atlas key does not have exactly 3 parts.")
        return parts[0], parts[1], parts[2]

    def _get_current_ip(self):
        """Fetches the current public IP address."""
        try:
            response = requests.get("https://api.ipify.org?format=json")
            response.raise_for_status()
            return response.json()['ip']
        except requests.RequestException as e:
            logger.error(f"Failed to fetch current IP address: {e}")
            return None

    def add_ip_to_access_list(self, ip_address=None, comment=""):
        """
        Adds an IP address to the Atlas project's access list.
        If no IP is provided, it uses the current public IP.
        """
        if not ip_address:
            ip_address = self._get_current_ip()
        
        if not ip_address:
            return False, "Could not determine IP address."

        url = f"{self.base_url}/accessList"
        payload = [{'ipAddress': ip_address, 'comment': comment}]

        try:
            response = requests.post(url, auth=self.auth, json=payload, headers=self.headers)
            response.raise_for_status()
            logger.info(f"Successfully added IP '{ip_address}' to the Atlas access list.")
            return True, response.json()
        except requests.RequestException as e:
            error_message = f"Error adding IP to access list: {e.response.text if e.response else e}"
            logger.error(error_message)
            return False, error_message

    def get_access_list(self):
        """Retrieves the current IP access list from Atlas."""
        url = f"{self.base_url}/accessList"
        try:
            response = requests.get(url, auth=self.auth, headers=self.headers)
            response.raise_for_status()
            return True, response.json()
        except requests.RequestException as e:
            error_message = f"Failed to retrieve IP access list: {e.response.text if e.response else e}"
            logger.error(error_message)
            return False, error_message
