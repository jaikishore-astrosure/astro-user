from datetime import datetime
import time
# from bson import ObjectId
import jwt

from django.conf import settings
from rest_framework import exceptions
from rest_framework.authentication import (
    TokenAuthentication,
    get_authorization_header
)

from jwt.exceptions import DecodeError
from common.services import VaultServiceManager, KeyDBServiceManager
# from config import MongoDBCollections
from api.v1.user_app.utils import generate_short_key


# import hashlib

# from common.decorators import log_execution_time

import logging
logger = logging.getLogger(__name__)

# formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# # Log to console
# console_handler = logging.StreamHandler()
# console_handler.setLevel(logging.DEBUG)
# console_handler.setFormatter(formatter)
# logger.addHandler(console_handler)


class CustomTokenAuthentication(TokenAuthentication):
    """
    Simple token based authentication.

    Clients should authenticate by passing the token key in the "Authorization"
    HTTP header, prepended with the string "Token".  For example:
    "Token 1234567890abcdef".  Token authentication is required to perform API
    """
    def __init__(self):
        self.invalid_token_str = "Invalid token"
        self.token_expired_str = "Token expired"
        self.mongodb_connection_error_str = "MongoDB connection error"
        self.keydb_connection_error_str = "KeyDB connection error"

    # @log_execution_time
    def extract_jwt_payload(self, token, public_key=settings.RSA_PUBLIC_KEY):
        """
        Extract the payload from a JWT token.

        Args:
            token (str): The JWT token.
            public_key (str): The public key used for verifying the token's signature.

        Returns:
            dict: The payload extracted from the token.
        """
        try:
            payload = jwt.decode(token, public_key, algorithms=['RS512'])
        except DecodeError:
            raise exceptions.AuthenticationFailed(self.invalid_token_str)
        
        if payload.get("type", None) != "2f":
            raise exceptions.AuthenticationFailed(self.invalid_token_str)
        
        expiry_timestamp = payload["expiry"]
        current_timestamp = round(time.time())
        
        if int(expiry_timestamp) < current_timestamp:
            raise exceptions.AuthenticationFailed(self.token_expired_str)
        
        return (payload, payload["token_key"], payload["path"])

    def validate_existing_token(self, vault_client, key, anon_flag, admin_flag=False):
        if anon_flag:
            bucket_path = f"{self.vault_obj.VAULT_ANON_USER_TOKEN_BUCKET_PATH}/{key}"
        else:
            if admin_flag:
                bucket_path = f"{self.vault_obj.VAULT_ADMIN_USER_TOKEN_BUCKET_PATH}/{key}"
            else:
                bucket_path = f"{self.vault_obj.VAULT_LOGIN_USER_TOKEN_BUCKET_PATH}/{key}"

        read_secret_result = None
        try:
            read_secret_result = vault_client.read(path=bucket_path)
        except Exception as e:
            print(e)

        return read_secret_result

    def get_vault_access_client(self):
        self.vault_obj = VaultServiceManager()
        vault_client = self.vault_obj.VAULT_APP_CLIENT
        if vault_client.is_authenticated():
            return vault_client
        return None

    # @log_execution_time
    def determine_key_token_type(self, key, path):
        anon_flag = False

        admin_flag = False

        if key.startswith('anon_'):
            anon_flag = True
        else:
            if path.startswith('admin_'):
                admin_flag = True
            else:
                admin_flag = False
            

        return (anon_flag, admin_flag)

    def lookup_and_verify_vault(self, key, anon_flag, admin_flag=False):
        vault_client = self.get_vault_access_client()
        valid = self.validate_existing_token(vault_client, key, anon_flag, admin_flag)

        return valid

    # @log_execution_time
    def authenticate(self, request):
        auth = get_authorization_header(request).split()

        # Authorization: Token 401f7ac837da42b97f613d789819ff93537bee6a
        # auth[0] = Token
        # auth[1] = 401f7ac837da42b97f613d789819ff93537bee6a

        token_index = 0
        token_key_index = 1

        if not auth or auth[token_index].lower() != self.keyword.lower().encode():
            return None

        if len(auth) == 1:
            raise exceptions.AuthenticationFailed(
                'Invalid token header. No credentials provided.')
        elif len(auth) > 2:
            raise exceptions.AuthenticationFailed(
                'Invalid token header. Token string should not contain spaces.')

        try:
            token_key = auth[token_key_index].decode()
        except UnicodeError:
            raise exceptions.AuthenticationFailed(
                'Invalid token header. Token string should not contain invalid characters.')
        
        res_authenticate_credentials = self.authenticate_credentials_or_token(request, token_key)
        
        # logger.info(f"--- Authenticate method took time : {end_time - start_time}")
        return res_authenticate_credentials

    def authenticate_credentials(self, request, payload):
        # _, key, path = self.extract_jwt_payload(token_key)
        key, path = payload.get("token_key"), payload.get("path")
        anon_flag, admin_flag = self.determine_key_token_type(key, path)
        validate = self.lookup_and_verify_vault(key, anon_flag, admin_flag)

        authentication_success = False

        if not validate:
            raise exceptions.AuthenticationFailed(self.invalid_token_str)
        else:
            expiry_timestamp = validate["data"]["expiry"]
            current_timestamp = round(time.time())
            if int(expiry_timestamp) < current_timestamp:
                raise exceptions.AuthenticationFailed(self.token_expired_str)
            else:
                authentication_success = True
                raw_data = {} # self.vault_obj.VAULT_APP_CLIENT.read(path=validate["data"]["ref_user_path"])["data"]
                user_data = {
                    'is_anon': anon_flag,
                    'id': validate["data"]["ref_user_id"] if not anon_flag else None,
                    'Authorization': f"Token {key}",
                    'raw_data': {**validate["data"], **raw_data} if anon_flag else raw_data
                }

                return [user_data, authentication_success]

    # @log_execution_time
    def validate_token(self, token_key, user_id, payload):
        try:
            
            is_valid = False
            message = ''
            
            short_key = generate_short_key(token=token_key)
            
            # Initialize KeyDB service manager
            keydb_service_manager = KeyDBServiceManager(db_index=settings.AUTH_DB_INDEX)

            # First check if token is whitelisted
            token_data = keydb_service_manager.get_jwt_token_data(user_id, short_key)
            if token_data:
                is_valid, message = keydb_service_manager.is_token_valid(user_id, short_key)
                if is_valid:
                    return user_id
            
            # Then check if token is blacklisted
            if keydb_service_manager.is_token_blacklisted(short_key, user_id):
                return None
                
            # valut lookup
            if not is_valid and 'expired' not in message:
                return self.verify_vault_and_store_token_in_keydb(payload, user_id, token_key, short_key)
                
            # If token data doesn't exist or is not valid, return None
            return None

        except Exception as e:
            print(f"==>> e: {e}")
            return self.verify_vault_and_store_token_in_keydb(payload, user_id, token_key, short_key)
    
    
    def verify_vault_and_store_token_in_keydb(self, payload, user_id, token_key, short_key):
        try:
            
            user_token_expired = False
            
            key, path = payload.get("token_key"), payload.get("path")
            
            anon_flag, admin_flag = self.determine_key_token_type(key, path)
            
            validate = self.lookup_and_verify_vault(key, anon_flag, admin_flag)
            
            if not validate:
                return None
            
            token_expiry = validate["data"]["expiry"]
            current_timestamp = round(time.time())
            
            # If token has expired, return None                
            if int(token_expiry) < current_timestamp:
                user_token_expired = True
                return None
            else:
                
                # Initialize KeyDB service manager
                keydb_service_manager = KeyDBServiceManager(db_index=settings.AUTH_DB_INDEX)
            
                # If token is valid then store it in KeyDB
                token_expiry_in_sec = round(token_expiry - current_timestamp)  # Convert to TTL in seconds
                
                token_data = {
                    'id': str(user_id),
                    'token': str(token_key),
                    'created_at': datetime.now(),
                    'expiry': token_expiry_in_sec,
                    'platform_type': None,
                    'device_type': None
                }
                
                keydb_service_manager.store_jwt_token(
                    user_id, short_key, token_data, token_expiry_in_sec
                )
                return user_id
            
        except Exception as e:
            print(f"==>> e: {e}")
            return user_id if not user_token_expired else None
            # raise exceptions.AuthenticationFailed(self.vault_connection_error_str)
    
    # @log_execution_time
    def authenticate_credentials_or_token(self, request, token_key):
        
        payload, key, path = self.extract_jwt_payload(token_key)
        
        if 'type' in payload:
            if payload.get('type') == '1f':
                res_authenticate_credentials = self.authenticate_credentials(request, payload)
            else:
            
                authentication_success = False
                anon_flag, _ = self.determine_key_token_type(key, path)
                
                user_id = None
                if token_key is not None:
                    user_id = self.validate_token(token_key, payload.get('id'), payload)
                    if not user_id:
                        raise exceptions.AuthenticationFailed(self.token_expired_str)
                    
                    authentication_success = True
                
                raw_data = {} # self.vault_obj.VAULT_APP_CLIENT.read(path=validate["data"]["ref_user_path"])["data"]
                user_data = {
                    'is_anon': anon_flag,
                    'id': user_id,
                    'Authorization': f"Token {key}",
                    'raw_data': raw_data
                } # user_data:  {'is_anon': False, 'id': '667d438bec20f982d2880edc', 'Authorization': 'Token 92959570374748450307573114602901', 'raw_data': {}}

                res_authenticate_credentials = [user_data, authentication_success]
        else:
            raise exceptions.AuthenticationFailed(self.token_expired_str)

        return res_authenticate_credentials
            
class OneFactorAuthentication(CustomTokenAuthentication):
     
    # @log_execution_time
    def extract_jwt_payload(self, token, public_key=settings.RSA_PUBLIC_KEY):
        """
        Extract the payload from a JWT token.

        Args:
            token (str): The JWT token.
            public_key (str): The public key used for verifying the token's signature.

        Returns:
            dict: The payload extracted from the token.
        """
        try:
            payload = jwt.decode(token, public_key, algorithms=['RS512'])
        except DecodeError:
            raise exceptions.AuthenticationFailed(self.invalid_token_str)
        
        if payload.get("type", None) != "1f":
            raise exceptions.AuthenticationFailed(self.invalid_token_str)
        
        expiry_timestamp = payload["expiry"]
        current_timestamp = round(time.time())
        
        if int(expiry_timestamp) < current_timestamp:
            raise exceptions.AuthenticationFailed(self.token_expired_str)
        
        return (payload, payload["token_key"], payload["path"])
    
    # @log_execution_time
    def authenticate_credentials(self, request, payload):
        # _, key, path = self.extract_jwt_payload(token_key)
        key, path = payload.get("token_key"), payload.get("path")
        anon_flag, admin_flag = self.determine_key_token_type(key, path)
        validate = self.lookup_and_verify_vault(key, anon_flag, admin_flag)

        authentication_success = False

        if not validate:
            raise exceptions.AuthenticationFailed(self.invalid_token_str)
        else:
            expiry_timestamp = validate["data"]["expiry"]
            current_timestamp = round(time.time())
            if int(expiry_timestamp) < current_timestamp:
                raise exceptions.AuthenticationFailed(self.token_expired_str)
            else:
                authentication_success = True
                raw_data = {} # self.vault_obj.VAULT_APP_CLIENT.read(path=validate["data"]["ref_user_path"])["data"]
                user_data = {
                    'is_anon': anon_flag,
                    'id': validate["data"]["ref_user_id"] if not anon_flag else None,
                    'Authorization': f"Token {key}",
                    'raw_data': {**validate["data"], **raw_data} if anon_flag else raw_data
                }

                return [user_data, authentication_success]



class SignUpAuthentication(CustomTokenAuthentication):
    def extract_jwt_payload(self, token, public_key=settings.RSA_PUBLIC_KEY):
        """
        Extract the payload from a JWT token.

        Args:
            token (str): The JWT token.
            public_key (str): The public key used for verifying the token's signature.

        Returns:
            dict: The payload extracted from the token.
        """
        try:
            payload = jwt.decode(token, public_key, algorithms=['RS512'])
        except DecodeError:
            raise exceptions.AuthenticationFailed(self.invalid_token_str)
        
        if payload.get("type", None) != "2f" and payload.get("registration_required", False):
            raise exceptions.AuthenticationFailed(self.invalid_token_str)
        
        expiry_timestamp = payload["expiry"]
        current_timestamp = round(time.time())
        
        if int(expiry_timestamp) < current_timestamp:
            raise exceptions.AuthenticationFailed(self.token_expired_str)
        
        return (payload["token_key"], payload["path"])
    
    def authenticate_credentials(self, request, token_key):
        key, path = self.extract_jwt_payload(token_key)
        return key, path
    

class GuestAuthentication(CustomTokenAuthentication):
    def extract_jwt_payload(self, token, public_key=settings.RSA_PUBLIC_KEY):
        """
        Extract the payload from a JWT token.

        Args:
            token (str): The JWT token.
            public_key (str): The public key used for verifying the token's signature.

        Returns:
            dict: The payload extracted from the token.
        """
        try:
            payload = jwt.decode(token, public_key, algorithms=['RS512'])
        except DecodeError:
            raise exceptions.AuthenticationFailed(self.invalid_token_str)

        if payload.get("type") != "2f" and payload.get("registration_required") != None:
            raise exceptions.AuthenticationFailed(self.invalid_token_str)
        
        expiry_timestamp = payload["expiry"]
        current_timestamp = round(time.time())
        
        if int(expiry_timestamp) < current_timestamp:
            raise exceptions.AuthenticationFailed(self.token_expired_str)
        
        return (payload["token_key"], payload["path"])
    
    def authenticate_credentials(self, request, token_key):
        key, path = self.extract_jwt_payload(token_key)
        return key, path



class ERPWebhookAuthentication(TokenAuthentication):
    def authenticate(self, request):
        auth = get_authorization_header(request).split()

        # Authorization: Token 401f7ac837da42b97f613d789819ff93537bee6a
        # auth[0] = Token
        # auth[1] = 401f7ac837da42b97f613d789819ff93537bee6a

        token_index = 0
        token_key_index = 1

        if not auth or auth[token_index].lower() != self.keyword.lower().encode():
            return None

        if len(auth) == 1:
            raise exceptions.AuthenticationFailed(
                'Invalid token header. No credentials provided.')
        elif len(auth) > 2:
            raise exceptions.AuthenticationFailed(
                'Invalid token header. Token string should not contain spaces.')

        try:
            token_key = auth[token_key_index].decode()
        except UnicodeError:
            raise exceptions.AuthenticationFailed(
                'Invalid token header. Token string should not contain invalid characters.')

        return self.authenticate_credentials(request, token_key)
    
    def authenticate_credentials(self, request, token_key):
        if token_key == settings.FRAPPE_AUTH_TOKEN or token_key == '990cd7a4f34f1e6:cd7b946377812f5':
            return (token_key, True)
        else:
            return (None, False)
    

class QueryParamTokenAuthenticator(CustomTokenAuthentication):
    def authenticate(self, request):
        token_key = request.query_params.get('token')
        if not token_key:
            return None
        return super().authenticate_credentials(request, token_key)


class SubscriptionMasterTokenAuthentication(TokenAuthentication):
    """
    Authenticates requests based on a static API token for the subscription master API.

    Clients should authenticate by passing the token key in the "Authorization"
    HTTP header, prepended with the string "Token ". For example:
        Authorization: Token YOUR_GENERIC_TOKEN_HERE
    """
    keyword = 'Token'

    def authenticate(self, request):
        """
        Authenticates a request using a token from the "Authorization" HTTP header.

        The token should be provided in the "Authorization" header as a string
        prefixed with "Token", e.g., "Token 1234567890abcdef". The method
        extracts and decodes the token, verifies its format, and checks its
        validity.

        Args:
            request: The HTTP request object containing the "Authorization" header.

        Raises:
            AuthenticationFailed: If the token is missing, improperly formatted, or
            contains invalid characters.

        Returns:
            The result of the `authenticate_credentials` method if the token is valid.
        """
        auth = get_authorization_header(request).split()

        # Authorization: Token 401f7ac837da42b97f613d789819ff93537bee6a
        # auth[0] = Token
        # auth[1] = 401f7ac837da42b97f613d789819ff93537bee6a

        token_index = 0
        token_key_index = 1

        if not auth or auth[token_index].lower() != self.keyword.lower().encode():
            raise exceptions.NotAuthenticated()

        if len(auth) == 1:
            raise exceptions.AuthenticationFailed(
                'Invalid token header. No credentials provided.')
        elif len(auth) > 2:
            raise exceptions.AuthenticationFailed(
                'Invalid token header. Token string should not contain spaces.')

        try:
            token_key = auth[token_key_index].decode()
        except UnicodeError:
            raise exceptions.AuthenticationFailed(
                'Invalid token header. Token string should not contain invalid characters.')

        return self.authenticate_credentials(request, token_key)
    
    def authenticate_credentials(self, request, key):
        """
        Checks the provided token against the expected master API token.

        Args:
            request (Request): The request object.
            key (str): The provided token.

        Returns:
            tuple: A tuple containing the user object and a boolean indicating
                the authentication status. If the token is valid, the user object
                is None and the boolean is True. Otherwise, the user object is None
                and the boolean is False.

        Raises:
            AuthenticationFailed: If the token is invalid or missing.
        """
        expected_token = settings.MASTER_API_KEY
        if not (key and expected_token): # Ensure both keys are not None or empty
             raise exceptions.AuthenticationFailed('Invalid token header. No credentials provided.')

        if key == expected_token:
            return (None, None)  # Return custom anonymous user with full permissions
        
        raise exceptions.AuthenticationFailed('Invalid token.')
    