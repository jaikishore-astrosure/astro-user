import hashlib
import json
import random
import string
import uuid
from datetime import datetime, timedelta
import time
from django.conf import settings
import os
from django.core.signing import Signer
import requests as R
from config.constants import Constants, MongoDBCollections
from common.services import MongoDBServiceManager
from icecream import ic as pretty_print

import logging
logger = logging.getLogger(__name__)

class VaultServiceManager:
    """
    A class to manage Vault services, including authentication, token management,
    and user credential handling.

    Attributes:
        VAULT_ADDRESS (str): The address of the Vault server.
        VAULT_APP_ROLE_ID (str): The role ID for the Vault app.
        VAULT_APP_SECRET_ID (str): The secret ID for the Vault app.
        VAULT_APP_CLIENT (obj): The Vault client object.
        VAULT_APP_CLIENT_TOKEN (str): The token for the Vault app client.
        VAULT_USER_CRED_BUCKET (str): The path for user credentials in Vault.
        VAULT_LOGIN_USER_TOKEN_BUCKET_PATH (str): The path for login user tokens in Vault.
        VAULT_ANON_USER_TOKEN_BUCKET_PATH (str): The path for anonymous user tokens in Vault.
        VAULT_GUEST_USER_CRED_BUCKET (str): The path for guest user credentials in Vault.
        VAULT_ADMIN_USER_CRED_BUCKET (str): The path for admin user credentials in Vault.
        VAULT_ADMIN_USER_TOKEN_BUCKET_PATH (str): The path for admin user tokens in Vault.
    """

    def __init__(self, vault_address=settings.VAULT_ADDRESS, 
                vault_app_role_id=settings.VAULT_APP_ROLE_ID, 
                vault_app_secret_id=settings.VAULT_APP_SECRET_ID, 
                vault_client_app=settings.VAULT_APP_CLIENT):
        """
        Initializes the VaultServiceManager with the provided Vault configurations.

        Args:
            vault_address (str): The address of the Vault server.
            vault_app_role_id (str): The role ID for the Vault app.
            vault_app_secret_id (str): The secret ID for the Vault app.
            vault_client_app (obj): The Vault client object.
        """
        self.VAULT_ADDRESS = vault_address
        self.VAULT_APP_ROLE_ID = vault_app_role_id
        self.VAULT_APP_SECRET_ID = vault_app_secret_id
        self.VAULT_APP_CLIENT = vault_client_app
        self.VAULT_APP_CLIENT_TOKEN = None

        self.VAULT_USER_CRED_BUCKET = settings.VAULT_USER_CRED_BUCKET
        self.VAULT_LOGIN_USER_TOKEN_BUCKET_PATH = settings.VAULT_LOGIN_USER_TOKEN_BUCKET_PATH
        self.VAULT_ANON_USER_TOKEN_BUCKET_PATH = settings.VAULT_ANON_USER_TOKEN_BUCKET_PATH
        self.VAULT_GUEST_USER_CRED_BUCKET = settings.VAULT_GUEST_USER_CRED_BUCKET
        self.VAULT_ADMIN_USER_CRED_BUCKET = settings.VAULT_ADMIN_USER_CRED_BUCKET
        self.VAULT_ADMIN_USER_TOKEN_BUCKET_PATH = settings.VAULT_ADMIN_USER_TOKEN_BUCKET_PATH

        self.VAULT_APP_CLIENT = self.connect(self.VAULT_APP_ROLE_ID, self.VAULT_APP_SECRET_ID, self.VAULT_APP_CLIENT)
        self.VAULT_APP_CLIENT_TOKEN = self.VAULT_APP_CLIENT.token
        pretty_print(self.VAULT_APP_CLIENT_TOKEN)

    def connect(self, vault_app_role_id, vault_app_secret_id, vault_client_app):
        """
        Connects to the Vault server using the provided role ID and secret ID, 
        and manages the Vault token.

        Args:
            vault_app_role_id (str): The role ID for the Vault app.
            vault_app_secret_id (str): The secret ID for the Vault app.
            vault_client_app (obj): The Vault client object.

        Returns:
            obj: The authenticated Vault client object.
        """
        VAULT_APP_ROLE_ID = vault_app_role_id
        VAULT_APP_SECRET_ID = vault_app_secret_id
        VAULT_APP_CLIENT = vault_client_app

        VAULT_TOKEN = Constants.VAULT_TOKEN
        VAULT_TOKEN_EXPIRY = Constants.VAULT_TOKEN_EXPIRY
        
        login_required = False

        if VAULT_TOKEN:
            if VAULT_TOKEN_EXPIRY <= str(round(time.time())):
                login_required = True
        else:
            login_required = True
        
        if login_required:
            VAULT_SESSION_OBJECT = VAULT_APP_CLIENT.auth.approle.login(
                role_id=VAULT_APP_ROLE_ID,
                secret_id=VAULT_APP_SECRET_ID
            )
            
            APPROLE_LEASE_DURATION = VAULT_SESSION_OBJECT["auth"]["lease_duration"]
            Constants.APPROLE_LEASE_DURATION = APPROLE_LEASE_DURATION

            try:
                mongodb_manager = MongoDBServiceManager()
    
                collection_name = MongoDBCollections.CONFIGURATIONS_COLLECTION
                query = {"_id": MongoDBCollections.VAULT_TOKEN_EXPIRY_ID}
                result = mongodb_manager.read_document(collection_name, query=query)
                print('result: ', result)
                VAULT_TOKEN_EXPIRY = result['VAULT_TOKEN_EXPIRY']

            except Exception as e:
                print("Exception : CONFIGURATION DOCUMENT NOT FOUND :", str(e))
                VAULT_TOKEN_EXPIRY = Constants.VAULT_TOKEN_EXPIRY_ADVANCE_TIME
            finally:
                mongodb_manager.disconnect()

            Constants.VAULT_TOKEN = VAULT_APP_CLIENT.token
            Constants.VAULT_TOKEN_EXPIRY = str(round(time.time()) + APPROLE_LEASE_DURATION - VAULT_TOKEN_EXPIRY)
        
        else:
            VAULT_APP_CLIENT.token = VAULT_TOKEN

        return VAULT_APP_CLIENT
    
    def sign(self, value):
        """
        Signs a given value using the Signer class.

        Args:
            value (str): The value to be signed.

        Returns:
            str: The signed value.
        """
        signer = Signer()
        return signer.sign(value)
    
    def unsign(self, value):
        """
        Unsigns a given value using the Signer class.

        Args:
            value (str): The value to be unsigned.

        Returns:
            str: The unsigned value.
        """
        signer = Signer()
        return signer.unsign(value)
    
    def save_token_to_json(self, token_data, filename):
        """
        Saves token data to a JSON file.

        Args:
            token_data (dict): The token data to save.
            filename (str): The name of the file to save the token data.
        """
        with open(filename, 'w') as file:
            json.dump(token_data, file)

    def load_token_from_json(self, filename):
        """
        Loads token data from a JSON file.

        Args:
            filename (str): The name of the file to load the token data from.

        Returns:
            dict: The loaded token data, or None if the file does not exist.
        """
        if os.path.exists(filename):
            with open(filename, 'r') as file:
                return json.load(file)
        return None
    
    def is_token_valid(self, token_data):
        """
        Validates whether a token is still valid based on its expiration time.

        Args:
            token_data (dict): The token data containing the expiration time.

        Returns:
            bool: True if the token is valid, False otherwise.
        """
        expiration_time = self.unsign(token_data["expiry"])
        expiration_time = int(expiration_time)
        current_time = round(time.time())
        advance_time = 86400 * 2  # check token 2 days beforehand, to avoid Vault authentication issues.

        # Infinite expiration time (for admins)
        if expiration_time == 0:
            return True
        else:
            time_difference = expiration_time - current_time
            return time_difference >= advance_time
    
    def generate_random_string(self, length):
        """
        Generates a random string of digits of the specified length.

        Args:
            length (int): The length of the random string.

        Returns:
            str: The generated random string.
        """
        letters = string.digits  # includes digits 0-9
        random_string = ''.join(random.choice(letters) for _ in range(length))
        return random_string

    def get_expiry_timestamp(self, expire_in_days=15, expire_in_mins=None):
        """
        Generates a Unix timestamp for a future expiry date.

        Args:
            expire_in_days (int, optional): Number of days until expiry. Defaults to 15.
            expire_in_mins (int, optional): Number of minutes until expiry. Defaults to None.

        Returns:
            int: The Unix timestamp representing the expiry date.
        """
        if expire_in_days:
            future_date = datetime.now() + timedelta(days=expire_in_days)
        
        if expire_in_mins:
            future_date = datetime.now() + timedelta(minutes=expire_in_mins)
            
        return int(round(future_date.timestamp()))

    def make_password(self, raw_password):
        """
        Hashes a raw password using SHA-256.

        Args:
            raw_password (str): The raw password to hash.

        Returns:
            str: The hashed password.
        """
        hashed_password = hashlib.sha256(str(raw_password).encode()).hexdigest()
        return hashed_password

    def check_password(self, raw_password, hashed_password):
        """
        Checks if the raw password matches the hashed password.

        Args:
            raw_password (str): The raw password to check.
            hashed_password (str): The hashed password to compare against.

        Returns:
            bool: True if the passwords match, False otherwise.
        """
        return self.make_password(raw_password) == hashed_password

    def generate_token_hash(self, anon=False):
        """
        Generates a SHA-256 hash for a token.

        Args:
            anon (bool, optional): If True, generates an anonymous token hash. Defaults to False.

        Returns:
            str: The generated token hash.
        """
        result = hashlib.sha256(uuid.uuid4().hex.encode()).hexdigest()
        if anon:
            return f"anon_{result}"
        return result

    def generate_random_anon_user_id(self):
        """
        Generates a random user ID for an anonymous user.

        Returns:
            str: The generated anonymous user ID.
        """
        result = hashlib.sha1(uuid.uuid4().hex.encode()).hexdigest()
        return f"anon_user_{result}"

    # Anon session creation
    def save_anon_secret(self, token_hash, expiry, user_id=None):
        """
        Save anonymous user secrets to Vault.

        Parameters:
        - token_hash (str): The hash of the token.
        - expiry (int): The expiry timestamp of the token.
        - user_id (str, optional): The user ID. If not provided, a random user ID will be generated.

        Returns:
        - tuple: A tuple containing a boolean indicating success, the token hash, the token secret path, and the expiry timestamp.
        """
        vault_client = self.VAULT_APP_CLIENT
        random_generated_user_id = self.generate_random_anon_user_id()
        anon_token_secret_path = f"{self.VAULT_ANON_USER_TOKEN_BUCKET_PATH}/{token_hash}"
        anon_user_cred_secret_path = f"{self.VAULT_GUEST_USER_CRED_BUCKET}/{user_id if user_id else random_generated_user_id}"

        anon_token_secret_data = {
            "ref_user_path": anon_user_cred_secret_path,
            "ref_user_id": random_generated_user_id,
            "expiry": expiry,
        }

        anon_user_cred_secret_data = {
            "hash_password": "",
            "id": user_id if user_id else random_generated_user_id,
            "active_auth_token_hash": token_hash,
            "ref_active_auth_token_path": anon_token_secret_path,
            "active_auth_expiry": expiry,
        }

        try:
            vault_client.write(path=anon_user_cred_secret_path, **anon_user_cred_secret_data)
            vault_client.write(path=anon_token_secret_path, **anon_token_secret_data)
        except Exception as e:
            exc = e
            raise exc

        return (True, token_hash, anon_token_secret_path, expiry)

    # User registration utility helper function
    def save_login_user_secret(self, token_hash, user_id, hashed_password, expiry, admin=False, **extra_secret_data):
        """
        Save registered user secrets to Vault.

        Parameters:
        - token_hash (str): The hash of the token.
        - user_id (str): The user ID.
        - hashed_password (str): The hashed password of the user.
        - expiry (int): The expiry timestamp of the token.
        - admin (bool, optional): Whether the user is an admin. Default is False.
        - extra_secret_data (dict, optional): Additional secret data to store.

        Returns:
        - tuple: A tuple containing a boolean indicating success, the token hash, the token secret path, and the expiry timestamp.
        """
        vault_client = self.VAULT_APP_CLIENT

        if admin:
            token_secret_path = f"{self.VAULT_ADMIN_USER_TOKEN_BUCKET_PATH}/{token_hash}"
            user_cred_secret_path = f"{self.VAULT_ADMIN_USER_CRED_BUCKET}/{user_id}"
        else:
            token_secret_path = f"{self.VAULT_LOGIN_USER_TOKEN_BUCKET_PATH}/{token_hash}"
            user_cred_secret_path = f"{self.VAULT_USER_CRED_BUCKET}/{user_id}"

        token_secret_data = {
            "expiry": expiry,
            "ref_user_path": user_cred_secret_path,
            "ref_user_id": user_id
        }

        user_cred_secret_data = {
            "id": user_id,
            "hash_password": hashed_password,
            "active_auth_token_hash": token_hash,
            "ref_active_auth_token_path": token_secret_path,
            "active_auth_expiry": expiry,
            "otp": self.generate_random_string(4),
            "otp_counter": 0,
            "otp_expiry": self.get_expiry_timestamp(expire_in_mins=10),
            "last_login_attempt_at": int(round(time.time())),
        }
        
        user_cred_secret_data.update(extra_secret_data)
        
        try:
            vault_client.write(path=user_cred_secret_path, **user_cred_secret_data)
            vault_client.write(path=token_secret_path, **token_secret_data)
        except Exception as e:
            exc = e
            raise exc

        return (True, token_hash, token_secret_path, expiry)

    # Read token utility function
    def fetch_vault_token(self, token_hash, admin=False):
        """
        Fetch a token from Vault.

        Parameters:
        - token_hash (str): The hash of the token.
        - admin (bool, optional): Whether to fetch an admin token. Default is False.

        Returns:
        - tuple: A tuple containing the token bucket path and the user secret result, or False if not found.
        """
        vault_client = self.VAULT_APP_CLIENT

        if admin:
            token_bucket_path = f"{self.VAULT_ADMIN_USER_TOKEN_BUCKET_PATH}/{token_hash}"
        else:
            token_bucket_path = f"{self.VAULT_LOGIN_USER_TOKEN_BUCKET_PATH}/{token_hash}"
        
        read_token_secret_result = None
        read_user_secret_result = None

        try:
            read_token_secret_result = vault_client.read(path=token_bucket_path)
        except Exception as e:
            exc = e
            raise exc

        if read_token_secret_result:
            try:
                user_bucket_path = f'{read_token_secret_result["data"]["ref_user_path"]}'
                read_user_secret_result = vault_client.read(path=user_bucket_path)
            except Exception as e:
                exc = e
                raise exc

            return (token_bucket_path, read_user_secret_result)
        else:
            return None, None

    # Read user_id utility function
    def fetch_vault_token_by_user_id(self, user_id, admin=False):
        """
        Fetch a token by user ID from Vault.

        Parameters:
        - user_id (str): The user ID.
        - admin (bool, optional): Whether to fetch an admin token. Default is False.

        Returns:
        - tuple: A tuple containing the user credential secret path and the user secret result.
        """
        vault_client = self.VAULT_APP_CLIENT

        _, user_cred_secret_path = self.get_token_and_secret_paths(token_hash=None, user_id=user_id, admin=admin)

        read_user_secret_result = None
        try:
            read_user_secret_result = vault_client.read(path=user_cred_secret_path)
        except Exception as e:
            exc = e
            raise exc

        return (user_cred_secret_path, read_user_secret_result)

    # Delete token utility function
    def delete_old_token(self, token_bucket_path):
        """
        Delete an old token from Vault.

        Parameters:
        - token_bucket_path (str): The path of the token bucket to delete.

        Returns:
        - bool: True if deletion was successful, otherwise raises an exception.
        """
        vault_client = self.VAULT_APP_CLIENT
        print("deleting old token", token_bucket_path)

        try:
            vault_client.delete(path=token_bucket_path)
            print("deleting old token", token_bucket_path)
        except Exception as e:
            exc = e
            raise exc

        return True

    # Update user information utility function
    def update_user_info(self, idx, old_data, new_data, user_type="user"):
        """
        Update user information in Vault.

        Parameters:
        - idx (str): The user index.
        - old_data (dict): The old user data.
        - new_data (dict): The new user data.
        - user_type (str, optional): The type of user ("user", "admin", or "guest"). Default is "user".

        Returns:
        - tuple: A tuple containing a boolean indicating success and the updated secret data.
        """
        if "raw_password" in new_data:
            new_data["hash_password"] = self.make_password(new_data.pop("raw_password"))

        # secret_data = {**old_data, **new_data}
        print('old_data: ', old_data)
        print('new_data: ', new_data)
        # print('1111 secret_data: ', secret_data)
        
        secret_data = old_data.copy()
        secret_data.update(new_data)
        print('2222 secret_data: ', secret_data)

        target_headers = {
            "X-Vault-Token": f"{self.VAULT_APP_CLIENT_TOKEN}"
        }

        if user_type == "guest":
            target_url = f"{self.VAULT_ADDRESS}/v1/{self.VAULT_GUEST_USER_CRED_BUCKET}/{idx}"
        elif user_type == "user":
            target_url = f"{self.VAULT_ADDRESS}/v1/{self.VAULT_USER_CRED_BUCKET}/{idx}"
        elif user_type == "admin":
            target_url = f"{self.VAULT_ADDRESS}/v1/{self.VAULT_ADMIN_USER_CRED_BUCKET}/{idx}"

        response = R.put(url=target_url, data=secret_data, headers=target_headers, timeout=30)

        if response:
            return (True, secret_data)
        
        return (False, old_data)

    # Primary save token to Vault method
    def save_token_to_vault(self, pretoken=None, user_id=None, raw_password=None, admin=False, **extra_secret_data):
        """
        Save a token to Vault for guest authentication or user registration.

        Parameters:
        - pretoken (str, optional): A pre-generated token. If not provided, a new token will be generated.
        - user_id (str, optional): The user ID (can be ID, email, or username).
        - raw_password (str, optional): The raw password entered by the user.
        - admin (bool, optional): Whether the user is an admin. Default is False.
        - extra_secret_data (dict, optional): Additional secret data to store.

        Returns:
        - tuple: A tuple containing a boolean indicating success, the token hash, the token secret path, and the expiry timestamp.
        """
        anon_user = False
        expiry = self.get_expiry_timestamp(expire_in_days=30)

        if not user_id:
            anon_user = True
            expiry = self.get_expiry_timestamp(expire_in_days=7)
            print("guest login expires in 7 days")

        if not pretoken:
            token_hash = self.generate_random_string(32)
        else:
            token_hash = pretoken

        hashed_password = None
        if raw_password:
            hashed_password = self.make_password(raw_password)

        if anon_user:
            return self.save_anon_secret(token_hash=token_hash, expiry=expiry, user_id=user_id)
        else:
            return self.save_login_user_secret(token_hash=token_hash, user_id=user_id, hashed_password=hashed_password, expiry=expiry, admin=admin, **extra_secret_data)

    def renew_token(self, token_hash, admin=False):
        """
        Renew a user token.

        This method renews the token for a guest or registered user by extending its expiry.
        Note: Anonymous tokens are not considered for renewal.

        Parameters:
        - token_hash (str): The hash of the token to renew.
        - admin (bool, optional): Whether the token is for an admin user. Default is False.

        Returns:
        - tuple: A tuple containing a boolean indicating the success of the renewal, the new token hash, the token secret path, and the new expiry timestamp.
        """
        if token_hash.startswith("anon_"):
            return False

        result = self.fetch_vault_token(token_hash, admin)
        updation_status = False
        deletion_status = False

        if result:
            token_bucket_path, read_user_secret_result = result

            # Use the existing master token for renewal and extend the expiry.
            new_token_hash = token_hash

            existing_user_id = read_user_secret_result["data"]["id"]
            existing_hashed_password = read_user_secret_result["data"]["hash_password"]
            new_expiry = self.get_expiry_timestamp(expire_in_days=30)
            updation_status, token_hash, token_secret_path, expiry = self.save_login_user_secret(
                token_hash=new_token_hash, user_id=existing_user_id, hashed_password=existing_hashed_password, expiry=new_expiry, admin=admin)

        if updation_status:
            deletion_status = self.delete_old_token(token_bucket_path)

        if not updation_status and not deletion_status:
            print("Invalid token or unable to connect to vault")
        else:
            if not updation_status:
                print("Updation Failed!")

            if not deletion_status:
                print("Deletion Failed!")

        status = updation_status and deletion_status
        return (status, token_hash, token_secret_path, expiry)
    
    def secrets_match(self, user_id, raw_password, read_user_secret_result):
        """
        Check if the provided user credentials match the stored secrets.

        Parameters:
        - user_id (str): The user ID.
        - raw_password (str): The raw password entered by the user.
        - read_user_secret_result (dict): The user secret result read from Vault.

        Returns:
        - bool: True if the credentials match, otherwise False.
        """
        login_success = False
        if raw_password in ["", None]:
            login_success = user_id == read_user_secret_result["data"]["id"]
        else:
            login_success = user_id == read_user_secret_result["data"]["id"] and self.make_password(raw_password) == read_user_secret_result["data"]["hash_password"]

        return login_success
    
    def validate_user(self, request_type_login=False, user_id=None, raw_password=None, admin=False):
        """
        Validate a user's credentials and token.

        This method checks if a token hash already exists and is within expiry. If not, it reuses the token.

        Parameters:
        - request_type_login (bool, optional): Whether the request is for login. Default is False.
        - user_id (str, optional): The user ID. Default is None.
        - raw_password (str, optional): The raw password entered by the user. Default is None.
        - admin (bool, optional): Whether the user is an admin. Default is False.

        Returns:
        - tuple: A tuple containing the login success status, the overall success status, the token hash, the token secret path, the expiry timestamp, the user block status, the remaining hours, and the remaining minutes.
        """
        success = False
        token_hash = None
        token_secret_path = None
        expiry = None
        login_success = False
        user_blocked = False
        remaining_hour = 0
        remaining_minutes = 0

        vault_client = self.VAULT_APP_CLIENT
        
        token_secret_path, user_cred_secret_path = self.get_token_and_secret_paths(token_hash, user_id, admin)
        
        try:
            read_user_secret_result = vault_client.read(path=user_cred_secret_path)
            if read_user_secret_result:
                token_secret_path = f'{read_user_secret_result["data"]["ref_active_auth_token_path"]}'
                
                user_blocked, remaining_hour, remaining_minutes = self._check_user_block_status(user_blocked, read_user_secret_result)
                
                read_token_secret_result = vault_client.read(path=token_secret_path)
                if request_type_login:
                    login_success = self.secrets_match(user_id=user_id, raw_password=raw_password, read_user_secret_result=read_user_secret_result)
                    
                if read_token_secret_result:
                    if not user_blocked:
                        if int(read_token_secret_result["data"]["expiry"]) > round(time.time()):
                            success = True
                            token_hash = read_user_secret_result["data"]["active_auth_token_hash"]
                            expiry = read_token_secret_result["data"]["expiry"]
                            success = self.reset_otp(user_cred_secret_path=user_cred_secret_path, user_cred_secret_data=read_user_secret_result, user_blocked=user_blocked)
                        else:
                            success, token_hash, _token_secret_path, expiry = self.save_token_to_vault(pretoken=None, user_id=user_id, raw_password=raw_password, admin=admin)
                            self.delete_old_token(token_secret_path)
                            token_secret_path = _token_secret_path
                    
                else:
                    success, token_hash, token_secret_path, expiry = self.save_token_to_vault(pretoken=None, user_id=user_id, raw_password=raw_password, admin=admin)
                
        except Exception as e:
            exc = e
            raise exc

        return login_success, success, token_hash, token_secret_path, expiry, user_blocked, remaining_hour, remaining_minutes

    def update_login_user_secret(self, user_cred_secret_data, otp_counter=0):
        """
        Update the login user secret in the Vault.

        This method updates the user credentials secret data in the Vault, including the OTP counter and last login attempt timestamp.

        Parameters:
        - user_cred_secret_data (dict): The user credentials secret data to update.
        - otp_counter (int, optional): The OTP counter to set. Default is 0.

        Returns:
        - tuple: A tuple containing a boolean indicating the success of the update, the token hash, and the token secret path.
        """
        vault_client = self.VAULT_APP_CLIENT
        user_id = user_cred_secret_data['data']['id']
        token_hash = user_cred_secret_data['data']['active_auth_token_hash']
        token_secret_path = user_cred_secret_data['data']['ref_active_auth_token_path']
        
        _, user_cred_secret_path = self.get_token_and_secret_paths(token_hash=None, user_id=user_id, admin=False)
        
        user_cred_secret_data = user_cred_secret_data['data']
        user_cred_secret_data['otp_counter'] = otp_counter
        user_cred_secret_data['last_login_attempt_at'] = int(round(time.time()))
               
        try:
            vault_client.write(path=user_cred_secret_path, **user_cred_secret_data)
        except Exception as e:
            exc = e
            self.traceback_print(e)
            raise exc

        return True, token_hash, token_secret_path
    
    def process_secrets(self, user_cred_secret_path, read_user_secret_result, otp):
        """
        Process the user credentials secrets for login.

        This method processes the user credentials secret data to verify the OTP and update the token details.

        Parameters:
        - user_cred_secret_path (str): The path to the user credentials secret in the Vault.
        - read_user_secret_result (dict): The user credentials secret data read from the Vault.
        - otp (str): The OTP entered by the user.

        Returns:
        - tuple: A tuple containing the login success status, the overall success status, the token hash, the token secret path, the OTP counter, and the expiry timestamp.
        """
        try:
            success = False
            login_success = False
            token_hash = None
            token_secret_path = None
            expiry = None
            otp_counter = 0
            
            if not read_user_secret_result:
                return login_success, success, token_hash, token_secret_path, otp_counter, expiry
            
            print('read_user_secret_result: ', read_user_secret_result) 
            user_id = read_user_secret_result["data"]['id']
            token_secret_path = read_user_secret_result["data"]['ref_active_auth_token_path']
            expiry = int(read_user_secret_result["data"]["active_auth_expiry"])
            current_time = round(time.time())
            
            if expiry > current_time:
                success = True
                token_hash = read_user_secret_result["data"]["active_auth_token_hash"]
                vault_otp = read_user_secret_result["data"]["otp"]
                old_otp_counter = read_user_secret_result["data"]["otp_counter"]
                
                if old_otp_counter < 5:
                    
                    login_success, otp_counter = self.check_and_validate_by_pass_otp(otp, read_user_secret_result, old_otp_counter)
                    
                    # if settings.BY_PASS_OTP or (user_id in settings.BY_PASS_OTP_FOR_USER):
                    #     if int(otp) == int(settings.BY_PASS_OTP_VALUE):
                    #         login_success = True
                    #         otp_counter = 0
                    
                    if not login_success and int(otp) == int(vault_otp):
                        login_success = True
                        _ = self.reset_otp(user_cred_secret_path, read_user_secret_result)
                        otp_counter = 0
                    elif not login_success:
                        otp_counter = old_otp_counter + 1
                    success, token_hash, token_secret_path = self.update_login_user_secret(read_user_secret_result, otp_counter)
                else:
                    otp_counter = Constants.OTP_MAX_TRIES
            else:
                success, token_hash, _token_secret_path, _ = self.save_token_to_vault(pretoken=None, user_id=user_id)
                self.delete_old_token(token_secret_path)
                token_secret_path = _token_secret_path
            return login_success, success, token_hash, token_secret_path, otp_counter, expiry
        except Exception as e:
            exc = e
            self.traceback_print(e)
            raise exc


    def check_and_validate_by_pass_otp(self, otp, read_user_secret_result, otp_counter):
        """
        Validate OTP based on bypass configurations.
        """
        try:
            login_type = read_user_secret_result["data"].get("login_type", None)
            mobile_number = read_user_secret_result["data"].get("mobile_number", '')


            # Define helper function for OTP match
            def is_otp_valid_by_pass(target_otp):
                return int(otp) == int(target_otp)

            # Define logic for mobile number bypass
            def handle_mobile_bypass():
                if settings.BY_PASS_OTP_FOR_USER_MOBILE_NUMBER == '*':
                    print("MOBILE BYPASS: All numbers")
                    return is_otp_valid_by_pass(settings.BY_PASS_OTP_VALUE)
                elif str(mobile_number) == str(settings.BY_PASS_OTP_FOR_USER_MOBILE_NUMBER):
                    print(f"MOBILE BYPASS: Specific number {mobile_number}")
                    return is_otp_valid_by_pass(settings.BY_PASS_OTP_VALUE)
                return False

            # Define logic for email bypass
            def handle_email_bypass():
                if settings.BY_PASS_EMAIL_OTP and login_type == 'email':
                    print("EMAIL BYPASS")
                    return is_otp_valid_by_pass(settings.BY_PASS_OTP_VALUE)
                return False

            # Main validation flow
            if settings.STAGE_SETUP == 'prod':
                if settings.BY_PASS_MOBILE_OTP and login_type == 'mobile_number':
                    if handle_mobile_bypass():
                        return True, otp_counter
            else:
                print('DEV OR UAT MODE') 
                if login_type == 'mobile_number' and handle_mobile_bypass():
                    return True, otp_counter
                if handle_email_bypass():
                    return True, otp_counter

            return False, otp_counter + 1

        except Exception as e:
            self.traceback_print(e)
            raise

                
    def _check_user_block_status(self, user_blocked, read_user_secret_result):
        """
        Check if the user is blocked.

        This method checks if the user is blocked based on the OTP counter and the last login attempt timestamp.

        Parameters:
        - user_blocked (bool): The initial blocked status of the user.
        - read_user_secret_result (dict): The user credentials secret data read from the Vault.

        Returns:
        - tuple: A tuple containing the updated blocked status, the remaining hours, and the remaining minutes.
        """
        if read_user_secret_result['data']['otp_counter'] >= Constants.OTP_MAX_TRIES:
                
            last_login_attempt_at = read_user_secret_result['data']['last_login_attempt_at']
            
            left_minutes, duration = self.find_remaining_time_from_timestamp(last_login_attempt_at)
            remaining_hour, remaining_minutes = duration['hours'], duration['minutes']

            if left_minutes == 0:
                user_blocked = False
        
            elif left_minutes < Constants.USER_BLOCK_TIMER_DURATION_MINUTES:
                user_blocked = True
            
            return user_blocked, remaining_hour, remaining_minutes
        return user_blocked, 0, 0

    def find_remaining_time_from_timestamp(self, past_timestamp):
        """
        Calculate the remaining time from a given past timestamp until the user block timer duration.

        This method calculates the remaining time (in hours and minutes) from a given past timestamp
        until the future timestamp defined by the user block timer duration.

        Parameters:
        - past_timestamp (int): The past timestamp to calculate from.

        Returns:
        - tuple: A tuple containing the remaining minutes and a dictionary with hours and minutes left.
        """
        duration = {
            'hours': 0,
            'minutes': 0
        }
        past_timestamp_str = datetime.fromtimestamp(int(past_timestamp))
        current_timestamp = round(time.time())
        current_timestamp_str = datetime.fromtimestamp(current_timestamp)
        current_timestamp = datetime.strptime(str(current_timestamp_str), '%Y-%m-%d %H:%M:%S')
        future_timestamp = past_timestamp_str + timedelta(minutes=Constants.USER_BLOCK_TIMER_DURATION_MINUTES)

        if future_timestamp > current_timestamp:
            time_difference = future_timestamp - current_timestamp
            duration_hours = time_difference.seconds // 3600
            duration_minutes = (time_difference.seconds // 60) % 60
            left_minutes = time_difference.seconds // 60
            
            duration['hours'] = duration_hours
            duration['minutes'] = duration_minutes
            
            return left_minutes, duration
        return 0, duration

    def reset_otp(self, user_cred_secret_path, user_cred_secret_data, user_blocked=False, otp=None, otp_expiry=None):
        """
        Reset the user's OTP and update the Vault with the new OTP.

        This method generates a new OTP, updates the OTP expiration timestamp, and writes the updated
        user credentials data to the Vault. If the user is not blocked and the OTP counter has reached
        its maximum tries, it resets the OTP counter.

        Parameters:
        - user_cred_secret_path (str): The path to the user credentials secret in the Vault.
        - user_cred_secret_data (dict): The user credentials secret data to update.
        - user_blocked (bool, optional): Indicates if the user is blocked. Default is False.

        Returns:
        - bool: A boolean indicating the success of the OTP reset operation.
        """
        vault_client = self.VAULT_APP_CLIENT
        status = False
        
        otp = otp if otp else self.generate_random_string(4)
        user_cred_secret_data = user_cred_secret_data['data']
        user_cred_secret_data['otp'] = otp
        user_cred_secret_data['otp_expiry'] = otp_expiry if otp_expiry else self.get_expiry_timestamp(expire_in_mins=10)
        
        if not user_blocked and user_cred_secret_data['otp_counter'] == Constants.OTP_MAX_TRIES:
            user_cred_secret_data['otp_counter'] = 0
        
        try:
            vault_client.write(path=user_cred_secret_path, **user_cred_secret_data)
            status = True
        except Exception as e:
            exc = e
            raise exc
        
        return status

    def get_token_and_secret_paths(self, token_hash, user_id, admin):
        """
        Get the token and secret paths in the Vault based on the user type.

        This method constructs and returns the token and secret paths in the Vault for either
        admin or regular users based on the provided parameters.

        Parameters:
        - token_hash (str): The token hash.
        - user_id (str): The user ID.
        - admin (bool): Indicates if the user is an admin.

        Returns:
        - tuple: A tuple containing the token secret path and the user credentials secret path.
        """
        if admin:
            token_secret_path = f"{self.VAULT_ADMIN_USER_TOKEN_BUCKET_PATH}/{token_hash}"
            user_cred_secret_path = f"{self.VAULT_ADMIN_USER_CRED_BUCKET}/{user_id}"
        else:
            token_secret_path = f"{self.VAULT_LOGIN_USER_TOKEN_BUCKET_PATH}/{token_hash}"
            user_cred_secret_path = f"{self.VAULT_USER_CRED_BUCKET}/{user_id}"

        return token_secret_path, user_cred_secret_path

    def validate_user_otp(self, otp, token_hash, request_type_login=False, user_id=None, admin=False):
        """
        Validate the user's OTP and process the secret paths.

        This method validates the user's OTP by reading the token and user credentials from the Vault,
        checking the OTP expiration, and processing the secrets for login.

        Parameters:
        - otp (str): The OTP entered by the user.
        - token_hash (str): The token hash.
        - request_type_login (bool, optional): Indicates if the request is for login. Default is False.
        - user_id (str, optional): The user ID. Default is None.
        - admin (bool, optional): Indicates if the user is an admin. Default is False.

        Returns:
        - tuple: A tuple containing the login success status, overall success status, token hash, token secret path, OTP counter, expiry timestamp, and message.
        """
        try:
            message = None
            user_blocked = False
            login_success = False
            success = False
            
            token_secret_path, _ = self.get_token_and_secret_paths(token_hash, user_id, admin)
            read_token_secret_result = self.VAULT_APP_CLIENT.read(path=token_secret_path)
            
            if not user_id and read_token_secret_result:
                user_cred_secret_path = read_token_secret_result['data']['ref_user_path']
            
            read_user_secret_result = self.VAULT_APP_CLIENT.read(path=user_cred_secret_path)
            
            otp_expiry_timestamp = read_user_secret_result['data']['otp_expiry']
            current_time = round(time.time())
            if current_time > otp_expiry_timestamp:
                success, token_hash, expiry, login_success, otp_counter, message = False, None, None, False, 0, "OTP is expired"
            elif read_token_secret_result and read_user_secret_result:
                
                # print('otp != read_user_secret_result[data][otp]: ', otp != read_user_secret_result['data']['otp'])
                # if otp != read_user_secret_result['data']['otp']:
                #     otp_counter = read_user_secret_result['data']['otp_counter']
                #     print('otp_counter: ', otp_counter)
                #     print('Constants.OTP_MAX_TRIES - 1: ', Constants.OTP_MAX_TRIES - 1)
                #     print('otp_counter == Constants.OTP_MAX_TRIES - 1: ', otp_counter == Constants.OTP_MAX_TRIES - 1)
                #     if otp_counter == Constants.OTP_MAX_TRIES - 1:
                #         otp_counter += 1
                #         success, token_hash, token_secret_path = self.update_login_user_secret(read_user_secret_result, otp_counter)
                
                user_blocked, remaining_hour, remaining_minutes = self._check_user_block_status(user_blocked, read_user_secret_result)
                
                if not user_blocked:
                    login_success, success, token_hash, token_secret_path, otp_counter, expiry = self.process_secrets(user_cred_secret_path, read_user_secret_result, otp)
                    
                    if not login_success:
                        user_blocked, remaining_hour, remaining_minutes = self._check_user_block_status(user_blocked, read_user_secret_result)
                        
                else:
                    login_success, success, token_hash, token_secret_path, otp_counter, expiry = False, False, None, None, 5, None
            else:
                success, token_hash, expiry, login_success, otp_counter = False, None, None, False, 0
        
        except Exception as e:
            exc = e
            self.traceback_print(e)
            raise exc

        if request_type_login:
            return login_success, success, token_hash, token_secret_path, otp_counter, expiry, message, user_blocked, remaining_hour, remaining_minutes
        return login_success, success, token_hash, token_secret_path, otp_counter, expiry, message, user_blocked, remaining_hour, remaining_minutes

    def authenticate_otp(self, otp, token_hash):
        """
        Authenticate the user's OTP for login.

        This method validates the user's OTP and retrieves the user's email if the OTP is valid and login is successful.

        Parameters:
        - otp (str): The OTP entered by the user.
        - token_hash (str): The token hash.

        Returns:
        - tuple: A tuple containing the login success status, overall success status, token hash, token secret path, OTP counter, expiry timestamp, user email, and message.
        """
        user_id = None
        admin = False
        user_email = None
        
        login_success, success, token_hash, token_secret_path, otp_counter, expiry, message, user_blocked, remaining_hour, remaining_minutes = self.validate_user_otp(otp=otp, token_hash=token_hash, request_type_login=True, user_id=user_id, admin=admin)
        
        if login_success and success:
            token_secret_path, read_user_secret_result = self.fetch_vault_token(token_hash)
            user_email = read_user_secret_result['data']['id'] if read_user_secret_result else None
        
        return (login_success, success, token_hash, token_secret_path, otp_counter, expiry, user_email, message, user_blocked, remaining_hour, remaining_minutes)

    def traceback_print(self, e):
        """
        Print the exception traceback details.

        This method prints the details of an exception including the exception message, type, filename, and line number.

        Parameters:
        - e (Exception): The exception to print the traceback for.
        """
        import sys
        exc_type, _, exc_tb = sys.exc_info()
        fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
        print("*" * 50, "\n Exception: {0}, \n Exception type: {1} \n File name: {2} \n Line number: {3} \n".format(str(e), exc_type, fname, exc_tb.tb_lineno), "*" * 50)

    def reset_otp_and_expiry(self, token_hash, otp=None, otp_expiry=None):
        token_bucket_path, read_user_secret_result = self.fetch_vault_token(token_hash=token_hash)
        
        user_secret_id = read_user_secret_result.get('data').get('id')
        
        otp_expiry = otp_expiry if otp_expiry else self.get_expiry_timestamp(expire_in_mins=5)
        otp =  otp if otp else self.generate_random_string(length=4)

        print('token_bucket_path, read_user_secret_result: ', token_bucket_path, read_user_secret_result)

        user_cred_secret_path, read_user_secret_result = self.fetch_vault_token_by_user_id(user_id=user_secret_id)
        status = self.reset_otp(user_cred_secret_path, read_user_secret_result, otp=otp, otp_expiry=otp_expiry)
        
        return status

