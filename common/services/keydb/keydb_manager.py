from django.conf import settings
import os
import sys
import redis
import ast
import logging


class KeyDBServiceManager:
    def __init__(self, db_index=0):
        try:
            # Initialize connection to KeyDB
            self.db_index = db_index  # Store the DB index
            self.client = redis.StrictRedis(
                host=settings.KEYDB_HOST,
                port=settings.KEYDB_PORT,
                # username=settings.KEYDB_USERNAME,
                # password=settings.KEYDB_PASSWORD,
                decode_responses=True,  # Decode responses into Python strings
                socket_timeout=settings.SOCKET_TIMEOUT,      # Timeout for socket operations
                retry_on_timeout=True   # Retry if the connection times out
            )
            self.client.execute_command("SELECT", self.db_index)  # Switch to the specified DB index
            self.client.ping()  # Test connection
            logging.info("Successfully connected to KeyDB.")
        except Exception as e:
            self._handle_exception(e)

    def set(self, key, value, expiry=None):
        """Set a key-value pair in KeyDB with optional expiry time (in seconds)."""
        value = str(value) # store value as a string always 
        try:
            if expiry:
                self.client.set(key, value, ex=expiry)
            else:
                self.client.set(key, value)
            logging.info(f"Key '{key}' set successfully in KeyDB (DB {self.db_index}).")

        except Exception as e:
            self._handle_exception(e)

    def get(self, key):
        """Get a value by key."""
        try:
            value = self.client.get(key)
            logging.info(f"Key '{key}' fetched successfully from KeyDB (DB {self.db_index}).")
            
            try:
                return ast.literal_eval(value)
            except Exception as e:
                return value

        except Exception as e:
            self._handle_exception(e)
            

    def delete(self, key):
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

    def delete_all(self):
        """Delete all keys from KeyDB."""
        try:
            keys = self.client.keys('*')  # Fetch all keys
            if not keys:
                logging.warning(f"No keys found in KeyDB (DB {self.db_index}).")
                return 0

            result = self.client.delete(*keys)
            logging.info(f"All keys deleted successfully from KeyDB. Total keys deleted: {result} (DB {self.db_index}).")
            return result
        except Exception as e:
            self._handle_exception(e)


    def keys(self, pattern="*"):
        """Retrieve all keys matching a pattern."""
        try:
            keys = self.client.keys(pattern)
            logging.info(f"Keys fetched successfully from KeyDB (DB {self.db_index}) with pattern '{pattern}'.")

            return keys
        except Exception as e:
            self._handle_exception(e)

    def store_jwt_token(self, user_id, short_key, token_data, token_expiry):
        """
        Store JWT token in KeyDB as a field in a hash with expiration.

        :param user_id: Unique user ID
        :param short_key: A short identifier for the token
        :param token_data: JWT token data (string)
        :param token_expiry: Expiration time in seconds
        """
        try:
            key = f"auth_token_lookup:{short_key}:{user_id}"
            self.client.hset(key, short_key, str(token_data))
            self.client.expire(key, token_expiry)
            logging.info(f"JWT Token stored successfully for User: {user_id}, Key: {short_key}")
        except Exception as e:
            self._handle_exception(e)

    def get_jwt_token_data(self, user_id, short_key):
        """
        Retrieve JWT token details from KeyDB.

        :param user_id: Unique user ID
        :param short_key: A short identifier for the token
        :return: Token data or None if not found
        """
        try:
            key = f"auth_token_lookup:{short_key}:{user_id}"
            token_data = self.client.hget(key, short_key)

            if token_data:
                logging.info(f"Token data fetched successfully for User: {user_id}, Key: {short_key}")
                return token_data

            logging.warning(f"No token found for User: {user_id}, Key: {short_key}")
            return None

        except Exception as e:
            self._handle_exception(e)
            return None

    def is_token_valid(self, user_id, short_key):
        """
        Check if a specific JWT token exists and is not expired.

        :param user_id: Unique user ID
        :param short_key: A short identifier for the token
        :return: (bool) True if valid, False if expired or missing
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
        
    def _handle_exception(self, exception):
        """Handle exceptions by logging and sending email alerts."""
        error_message = f"An error occurred in KeyDBService (DB {self.db_index}): {str(exception)}"
        logging.error(error_message)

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

        # Log the traceback for debugging purposes
        self.get_traceback_str(exception)
        
        # Reraise the exception to handle it further upstream if needed
        raise exception

    def get_traceback_str(self, e):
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
        
