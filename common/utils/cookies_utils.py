import datetime

class CookieService:
    @staticmethod
    def create_session_cookie(response, key, value, expiry):
        """
        Create a session cookie in the response.

        Args:
            response (Response): The response object to add the cookie to.
            key (str): The name of the cookie.
            value (str): The value of the cookie.
            token_expiry (int): The timestamp when the cookie should expire.

        Returns:
            Response: The response object with the cookie set.
        """
        response.set_cookie(
            key=key,
            value=value,
            expires=datetime.datetime.fromtimestamp(expiry),
            path='/',
            domain='localhost',
            secure=False,
            httponly=True,
            samesite='Lax'
        )
        return response

        # # set httpOnly session cookie.
        # response.set_cookie(key="session-id", value=final_jwt_token,
        #     expires=datetime.datetime.fromtimestamp(token_expiry), path='/', domain='localhost',
        #     secure=False, httponly=True, samesite='lax'
        # )
        
        # # Cookie settings based on environment
        # SECURE_COOKIE_SETTINGS = {
        #     "secure": not DEBUG,
        #     "domain": 'example.com' if not DEBUG else 'localhost',
        #     "samesite": 'Lax' if not DEBUG else 'None',
        # }