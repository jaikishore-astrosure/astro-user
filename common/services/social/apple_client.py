import jwt
from datetime import datetime, timedelta
import requests
from django.conf import settings

class AppleSocialLogin:

    def __init__(self):
        
        self.team_id = settings.APPLE_TEAM_ID
        self.client_id = settings.APPLE_CLIENT_ID
        self.private_key_data = settings.APPLE_PRIVATE_KEY
        self.headers = {"kid": settings.APPLE_KEY_ID}

    def get_client_secret(self, expired = False):
        global APPLE_CLIENT_SECRET
        if 'APPLE_CLIENT_SECRET' in globals() and not expired:
            return APPLE_CLIENT_SECRET
        APPLE_CLIENT_SECRET = self._generate_client_secret()
        return APPLE_CLIENT_SECRET

    def _generate_client_secret(self):

        payload = {
            "iss": self.team_id,
            "iat": datetime.now(),
            "exp": datetime.now() + timedelta(days=180),
            "aud": "https://appleid.apple.com",
            "sub": self.client_id,
        }

        client_secret = jwt.encode(
            payload, self.private_key_data, algorithm="ES256", headers=self.headers
        )

        return client_secret

    def validate_token(self, token, client_secret):
        headers = {"content-type": "application/x-www-form-urlencoded"}
        url = "https://appleid.apple.com/auth/token"

        data = {
            "client_id": self.client_id,
            "client_secret": client_secret,
            "code": token,
            "grant_type": "authorization_code",
        }

        res = requests.post(url, data=data, headers=headers)
        return res