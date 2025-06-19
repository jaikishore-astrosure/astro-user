import requests
from ..social.apple_client import AppleSocialLogin
import jwt

class SocialLoginServiceManager:
    """
    A manager class for verifying social login tokens from various providers.
    """

    @staticmethod
    def verify_token(provider, token, platform_type):
        """
        Verify the given token for the specified provider.

        Args:
            provider (str): The social login provider (e.g., 'google', 'facebook', 'twitter', 'instagram').
            token (str): The access token to verify.
            platform_type(str): type for android, ios or web

        Returns:
            dict: A dictionary containing the verification result, with keys 'success', 'data' (if successful), and 'message' (if unsuccessful).
        """
        if provider.lower() == 'google':
            return SocialLoginServiceManager.verify_google_token(token)
        elif provider.lower() == 'facebook':
            return SocialLoginServiceManager.verify_facebook_token(token)
        elif provider.lower() == 'twitter':
            return SocialLoginServiceManager.verify_twitter_token(token)
        elif provider.lower() == 'instagram':
            return SocialLoginServiceManager.verify_instagram_token(token)
        elif provider.lower() == 'apple':
            return SocialLoginServiceManager.verify_apple_token(token, platform_type)
        else:
            return {
                'success': False,
                'message': 'Unsupported provider'
            }

    @staticmethod
    def verify_google_token(token):
        """
        Verify a Google access token.

        Args:
            token (str): The Google access token to verify.

        Returns:
            dict: A dictionary containing the verification result, with keys 'success', 'data' (if successful), and 'message' (if unsuccessful).
        """
        url = 'https://www.googleapis.com/oauth2/v1/tokeninfo'
        params = {'access_token': token}
        response = requests.get(url, params=params)
        
        if response.status_code == 200:
            response_data = response.json()
            
            data = {
                'id': response_data.get('user_id'),
                'email': response_data.get('email'),
                'name': response_data.get('name')
            }
            return {
                'success': True,
                'data': data
            }
        else:
            return {
                'success': False,
                'message': response.json()
            }

    @staticmethod
    def verify_facebook_token(token):
        """
        Verify a Facebook access token.

        Args:
            token (str): The Facebook access token to verify.

        Returns:
            dict: A dictionary containing the verification result, with keys 'success', 'data' (if successful), and 'message' (if unsuccessful).
        """
        url = 'https://graph.facebook.com/me'
        params = {
            'fields': 'name,gender,location,email',
            'access_token': token
        }
        response = requests.get(url, params=params)
        
        if response.status_code == 200:
            response_data = response.json()
            data = {
                'id': response_data.get('id'),
                'email': response_data.get('email'),
                'name': response_data.get('name')
            }
            return {
                'success': True,
                'data': data
            }
        else:
            return {
                'success': False,
                'message': response.json().get('error', {}).get('message', 'Invalid token')
            }

    @staticmethod
    def verify_twitter_token(token):
        """
        Verify a Twitter access token.

        Args:
            token (str): The Twitter access token to verify.

        Returns:
            dict: A dictionary containing the verification result, with keys 'success', 'data' (if successful), and 'message' (if unsuccessful).
        """
        url = 'https://api.twitter.com/2/tokens'
        headers = {'Authorization': f'Bearer {token}'}
        response = requests.get(url, headers=headers)
        
        if response.status_code == 200:
            return {
                'success': True,
                'data': response.json()
            }
        else:
            return {
                'success': False,
                'message': response.json().get('detail', 'Invalid token')
            }

    @staticmethod
    def verify_instagram_token(token):
        """
        Verify an Instagram access token.

        Args:
            token (str): The Instagram access token to verify.

        Returns:
            dict: A dictionary containing the verification result, with keys 'success', 'data' (if successful), and 'message' (if unsuccessful).
        """
        # url = 'https://graph.instagram.com/debug_token'
        # params = {
        #     'input_token': token,
        #     'access_token': '7cf3d8a9cc4bc07f9d004e55d759bd06'
        # }
        # 7cf3d8a9cc4bc07f9d004e55d759bd06
        url = 'https://graph.instagram.com/me'
        params = {
            'fields': 'id', # ,media_count,account_type,expiry
            'access_token': token
        }
        response = requests.get(url, params=params)
        print('response: ', response.text)
        print('response: ', response.json())
        
        print('response.status_code: ', response.status_code)
        if response.status_code == 200:
            return {
                'success': True,
                'data': response.json().get('data')
            }
        else:
            return {
                'success': False,
                'message': response #.json() # .get('error', {}).get('message', 'Invalid token')
            }

    @staticmethod
    def verify_apple_token(token, platform_type, retry_count=0):
        """
        Verify an Apple access token.

        Args:
            token (str): The Apple access token to verify.
            retry_count (int): To generate client secret if expired

        Returns:
            dict: A dictionary containing the verification result, with keys 'success', 'data' (if successful), and 'message' (if unsuccessful).
        """

        apple_obj = AppleSocialLogin()
        client_secret = apple_obj.get_client_secret(platform_type)
        response = apple_obj.validate_token(token=token, client_secret=client_secret)

        if response.status_code == 200:
            response_data = response.json()
            decoded_data = jwt.decode(response_data['id_token'], 
                                      "",
                                      verify=False,
                                      options={"verify_signature": False},
                                      algorithms=["HS256"],
                                    )
            data = {
                'id': decoded_data.get('id'),
                'email': decoded_data.get('email'),
                'name': decoded_data.get('name'),
                'is_private_email': decoded_data.get('is_private_email')
            }
            return {
                'success': True,
                'data': data
            }
        else:
            if response.status_code == 400 and retry_count < 1:
                # if client request is expired it gives bad request so generating it again.
                # We can update the logic later as it can be valid for 180 days.
                retry_count += 1
                client_secret = apple_obj.get_client_secret(platform_type, expired=True)
                return SocialLoginServiceManager.verify_apple_token(token, platform_type, retry_count)
            else:
                return {
                    'success': False,
                    'message': response.json().get('error', 'Invalid token')
                }
