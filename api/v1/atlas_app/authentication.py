import os
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from django.utils.translation import gettext_lazy as _

class AtlasAPITokenAuthentication(BaseAuthentication):
    """
    Custom authentication class for Atlas API.

    This authentication class checks for a specific token in the 'Authorization' header.
    The token is expected to be in the format 'Bearer <your_token>'.
    The valid token is retrieved from the 'ATLAS_API_ACCESS_TOKEN' environment variable.
    """
    def authenticate(self, request):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return None

        token = auth_header.split(' ')[1]
        valid_token = os.environ.get('ATLAS_API_ACCESS_TOKEN')

        if not valid_token:
            raise AuthenticationFailed(_('Atlas API access token is not configured on the server.'))

        if token != valid_token:
            raise AuthenticationFailed(_('Invalid or expired token.'))

        return (None, None)  # Authentication successful, no user object needed
