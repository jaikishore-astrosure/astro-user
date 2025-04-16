import datetime
import json
from typing import Any, List, Optional, Tuple
from django.conf import settings
import os
import sys
import redis
import ast
import logging


class KeyDBServiceManager:
    def __init__(self,  db_index: int = 0) -> None:
    
    # def __init__(self, keydb_host: str = settings.KEYDB_HOST, keydb_port: int = settings.KEYDB_PORT,
    #         keydb_username: str = settings.KEYDB_USERNAME, keydb_password: str = settings.KEYDB_PASSWORD,
    #         keydb_socket_timeout: int = settings.SOCKET_TIMEOUT, db_index: int = 0) -> None:
        """
        Initialize a connection to KeyDB.

        :param host: The hostname or IP address of the KeyDB server (str)
        :param port: The port number of the KeyDB server (int)
        :param username: The username to use for authentication (str)
        :param password: The password to use for authentication (str)
        :param socket_timeout: The timeout in seconds for socket operations (int)
        :param db_index: The index of the database to use (int)
        :return: None
        """
        try:
            # Initialize connection to KeyDB
            self.db_index = db_index  # Store the DB index
            
            self.keydb_host = settings.KEYDB_HOST
            self.keydb_port = settings.KEYDB_PORT
            self.keydb_username = settings.KEYDB_USERNAME
            self.keydb_password = settings.KEYDB_PASSWORD
            self.keydb_socket_timeout = settings.SOCKET_TIMEOUT
        
            keydb_options = {
                'host': self.keydb_host,
                'port': self.keydb_port,
                'decode_responses': True, # Decode responses into Python strings
                'socket_timeout': self.keydb_socket_timeout,  # Timeout for socket operations
                'retry_on_timeout': True # Retry if the connection times out
            }

            if self.keydb_username and self.keydb_password:
                keydb_options.update({
                    'username': self.keydb_username,
                    'password': self.keydb_password
                })

            self.client = redis.StrictRedis(**keydb_options)
            self.client.execute_command("SELECT", self.db_index)  # Switch to the specified DB index
            self.client.ping()  # Test connection
            logging.info("Successfully connected to KeyDB.")
            
        except redis.RedisError as e:
            logging.error("Failed to connect to KeyDB: %s", e)
            self._handle_exception(e)
            
        except Exception as e:
            logging.error("Exception : Failed to connect to KeyDB: %s", e)
            self._handle_exception(e)

    def set(self, key: str, value: str, expiry: int = None) -> None:
        """
        Set a key-value pair in KeyDB with optional expiry time (in seconds).

        :param key: The key to set (str)
        :param value: The value to associate with the key (str)
        :param expiry: The expiry time in seconds (int)
        :return: None
        """
        try:
            if expiry:
                self.client.set(key, json.dumps(value), ex=expiry)
            else:
                self.client.set(key, json.dumps(value))
            logging.info(f"Key '{key}' set successfully in KeyDB (DB {self.db_index}).")

        except Exception as e:
            self._handle_exception(e)

    def get(self, key: str) -> Any:
        """Get a value by key."""
        try:
            value = self.client.get(key)
            logging.info(f"Key '{key}' fetched successfully from KeyDB (DB {self.db_index}).")
            
            try:
                return json.loads(value)
                # return ast.literal_eval(value.decode('utf-8'))
            except Exception as e:
                print(f"==>> e: {e}")
                return value

        except Exception as e:
            self._handle_exception(e)
            
    def delete(self, key: str) -> int:
        """Delete a key from KeyDB."""
        try:
            result = self.client.delete(key)
            if result:
                logging.info(f"Key '{key}' deleted successfully from KeyDB (DB {self.db_index}).")
            else:
                logging.warning(f"Key '{key}' not found in KeyDB (DB {self.db_index}).")
            return result
        except Exception as e:
            self._handle_exception(e)

    def delete_all(self) -> int:
        """Delete all keys from KeyDB."""
        try:
            keys = self.client.keys('*')  # Fetch all keys
            if not keys:
                logging.warning(f"No keys found in KeyDB (DB {self.db_index}).")
                return 0

            result = self.client.delete(*keys)  # type: ignore
            logging.info(f"All keys deleted successfully from KeyDB. Total keys deleted: {result} (DB {self.db_index}).")
            return result
        except Exception as e:
            self._handle_exception(e)

    def keys(self, pattern: str = "*") -> List[bytes]:
        """Retrieve all keys matching a pattern."""
        try:
            keys = self.client.keys(pattern)
            logging.info(f"Keys fetched successfully from KeyDB (DB {self.db_index}) with pattern '{pattern}'.")
            return list(keys)  # type: ignore
        except Exception as e:
            self._handle_exception(e)

    def store_jwt_token(self, user_id: str, short_key: str, token_data: dict, token_expiry: int) -> None:
        """
        Store JWT token in KeyDB as a field in a hash with expiration.

        :param user_id: Unique user ID
        :param short_key: A short identifier for the token
        :param token_data: JWT token data (dictionary)
        :param token_expiry: Expiration time in seconds
        """
        try:
            key = f"auth_token_lookup:{short_key}:{user_id}"
            if 'created_at' in token_data and isinstance(token_data['created_at'], datetime.datetime):
                token_data['created_at'] = token_data['created_at'].strftime('%Y-%m-%d %H:%M:%S')                
            self.client.hset(key, short_key, json.dumps(token_data))
            self.client.expire(key, token_expiry)
            logging.info(f"JWT Token stored successfully for User: {user_id}, Key: {short_key}")
        except Exception as e:
            self._handle_exception(e)

    def get_jwt_token_data(self, user_id: str, short_key: str) -> Optional[bytes]:
        """
        Retrieve JWT token details from KeyDB.

        :param user_id: Unique user ID
        :param short_key: A short identifier for the token
        :return: Token data or None if not found
        """
        try:
            key = f"auth_token_lookup:{short_key}:{user_id}"
            token_data = self.client.hget(key, short_key)

            if token_data is not None:
                logging.info(f"Token data fetched successfully for User: {user_id}, Key: {short_key}")
                return token_data

            logging.warning(f"No token found for User: {user_id}, Key: {short_key}")
            return None

        except Exception as e:
            self._handle_exception(e)
            return None

    def is_token_valid(self, user_id: str, short_key: str) -> Tuple[bool, str]:
        """
        Check if a specific JWT token exists and is not expired.

        :param user_id: Unique user ID
        :param short_key: A short identifier for the token
        :return: (bool, str) True if valid, False if expired or missing
                 along with a message
        """
        try:
            key = f"auth_token_lookup:{short_key}:{user_id}"

            if not self.client.hexists(key, short_key):
                return False, "Token not found or expired"

            ttl = self.client.ttl(key)

            if ttl > 0:
                return True, f"Token is valid for {ttl} seconds"
            else:
                return False, "Token has expired"

        except Exception as e:
            self._handle_exception(e)
            return False, "Error while checking token validity"
        
    def blacklist_token(self, user_id: str, short_key: str, blacklist_data: str, expiry: int = None) -> bool:
        """
        Blacklist a token instead of deleting it.
        
        :param user_id: User ID associated with the token
        :param short_key: Short key for the token
        :param blacklist_data: The actual token value
        :param expiry: Time in seconds to keep the token in blacklist
        :return: True if blacklisting was successful, False otherwise
        """
        try:
            # Create a blacklist key with token information
            blacklist_key = f"blacklisted_token:{short_key}:{user_id}"
            
            # Store in KeyDB with expiry
            self.client.hset(blacklist_key, short_key, json.dumps(blacklist_data))
            self.client.expire(blacklist_key, expiry)
            
            logging.info(f"Token for user {user_id} with short_key {short_key} has been blacklisted")
            return True
            
        except Exception as e:
            self._handle_exception(e)
            return False

    def is_token_blacklisted(self, short_key: str, user_id: str) -> bool:
        """
        Check if a token is blacklisted.
        
        :param short_key: Short key for the token
        :return: True if token is blacklisted, False otherwise
        """
        try:
            blacklist_key = f"blacklisted_token:{short_key}:{user_id}"
            result = self.client.hget(blacklist_key, short_key)
            return result is not None
        except Exception as e:
            self._handle_exception(e)
            return False
            
    def _handle_exception(self, exception: Exception) -> None:
        """Handle exceptions by logging and sending email alerts."""
        error_message = f"An error occurred in KeyDBService (DB {self.db_index}): {exception}"
        logging.error(error_message)

        # Log the traceback for debugging purposes
        self.get_traceback_str(exception)

        # Send an email notification
        # try:
        #     send_mail(
        #         subject="KeyDB Service Error",
        #         message=error_message,
        #         from_email=settings.DEFAULT_FROM_EMAIL,
        #         recipient_list=settings.ADMIN_EMAIL,
        #         fail_silently=False,
        #     )
        #     logging.info("Error notification email sent successfully.")
        # except SMTPException as email_error:
        #     logging.error(f"Failed to send error notification email: {email_error}")
        
        # Reraise the exception to handle it further upstream if needed
        raise exception

    def get_traceback_str(self, e: Exception) -> None:
        """
        Logs detailed information about an exception.

        Args:
            e (Exception): The exception to log.

        Logs:
            Detailed information about the exception including type, filename, and line number.
        """
        # Get exception type, value, and traceback
        exc_type, _, exc_tb = sys.exc_info()

        # Get the filename from the traceback object
        fname = os.path.basename(exc_tb.tb_frame.f_code.co_filename)

        # Log the detailed exception information
        logger_error = (
            "\n" + "*" * 50 +
            f"\nException: {str(e)}" +
            f"\nException type: {exc_type.__name__}" +
            f"\nFile name: {fname}" +
            f"\nLine number: {exc_tb.tb_lineno}" +
            "\n" + "*" * 50
        )
        print(logger_error)
        logging.error(logger_error)
        