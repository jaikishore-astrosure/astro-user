
class Constants:
    
    """
    This class defines various constants used throughout the application..
    """

    VERSION = 1

    # OTP CONFIGURATION
    USER_BLOCK_TIMER_DURATION_MINUTES = 5

    OTP_TIMER_DURATION_SECONDS = 45
    OTP_MAX_TRIES = 5

    OTP_BLOCK_ERROR_MESSAGE_VALUE = "Incorrect OTP entered multiple times. Try after {0}"

    OTP_FAILED_ONE = "Shucks, that didn't work. Try again?"
    OTP_FAILED_TWO_THREE = "OTP resent {0}/{1} times"
    OTP_FAILED_FOUR = OTP_FAILED_TWO_THREE + ". This will be the last attempt for an OTP. Make it count!"
    OTP_FAILED_BLOCKED = OTP_FAILED_TWO_THREE + ". You are now blocked for {2} hours."

    # VAULT CONFIGURATION    
    VAULT_TOKEN_EXPIRY_ADVANCE_TIME = 30
    VAULT_TOKEN = None
    VAULT_TOKEN_EXPIRY = None
    APPROLE_LEASE_DURATION = None
    
    EMAIL_SUBJECT_TEXT = "OTP for AstroKure Account Verification"
    
    SMS_SUBJECT_TEXT = "AstroKure Login OTP"
    SMS_BODY_TEXT = "Your AstroKure login OTP is: {otp_code}. Do not share this OTP with anyone. Thank you for choosing AstroKure."
    
class MongoDBDocuments:
    
    """
    This class defines constants representing the names of MongoDB collections and specific document identifiers
    used within the application.
    """
    
    CONFIGURATIONS_COLLECTION = 'configurations'
    VAULT_TOKEN_EXPIRY_ID = "vault_token_expiry"
    
    USER_DEVICE_TOKENS_COLLECTION = 'user_device_tokens'
    USER_COLLECTION = 'registered_users'
    USER_PROFILE_COLLECTION = 'user_profiles'
    