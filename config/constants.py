
class Constants:
    
    """
    This class defines various constants used throughout the application..
    """

    VERSION = 1

    # OTP CONFIGURATION
    USER_BLOCK_TIMER_DURATION_MINUTES = 45
    
    OTP_TIMER_DURATION_SECONDS = 60
    OTP_MAX_TRIES = 5

    # VAULT CONFIGURATION    
    VAULT_TOKEN_EXPIRY_ADVANCE_TIME = 30
    VAULT_TOKEN = None
    VAULT_TOKEN_EXPIRY = None
    APPROLE_LEASE_DURATION = None
    
    OTP_BLOCK_ERROR_MESSAGE_VALUE = "Incorrect OTP entered multiple times. Try after {0}"

    OTP_FAILED_ONE = "Sorry, that didn't work. Please try again."
    OTP_FAILED_TWO_THREE = "OTP resent {0}/{1} times"
    OTP_FAILED_FOUR = OTP_FAILED_TWO_THREE + ". This will be the last attempt for an OTP. Make it count!"
    OTP_FAILED_BLOCKED = OTP_FAILED_TWO_THREE + ". You are now blocked for {2} hours."
    
    EMAIL_SUBJECT_TEXT = "OTP for AstroSure Account Verification"
    
    # SMS_SUBJECT_TEXT = "AstroKure Login OTP"
    # SMS_BODY_TEXT = "Your AstroKure login OTP is: {otp_code}. Do not share this OTP with anyone. Thank you for choosing AstroKure."
    
    LOGIN_OTP_VALID_FOR_MINUTES = 10
    LOGIN_OTP_SENDER = "ASTSUR"
    LOGIN_OTP_SMS_BODY_TEXT = "{otp_code} is the OTP to login to AstroSure. Valid for next {valid_till} minutes."
    
    AUTH_TOKEN_VALID_FOR_DAYS = 365
    AUTH_TOKEN_EXPIRY_IN_SECONDS = 31536000  # 365 days # AUTH_TOKEN_VALID_FOR_DAYS * 24 * 60 * 60
    
    APP_VERSION_CONFIG_EXPIRY = 3600 # 1 hour
    
    WELCOME_MESSAGE_SUBJECT_TEXT = "Welcome to AstronSure"
    SMS_WELCOME_MESSAGE_BODY_TEXT = f"""
        Dear {0},
        
        We are delighted to welcome you to AstroSure.
        
        Thank you for signing up and becoming a part of our community. We're excited to have you on board and look forward to providing you with an exceptional experience.
        
        Best Regards,
        The AstroSure Team
    """
    
    USER_SUB_PROFILES_MAX_LIMIT = 1
    
    PERMISSION_DENIED_ERROR = "You do not have permission to perform this action"
    
    # SUBSCRIPTION MASTER API
    SUBSCRIPTION_MASTER_API_TOKEN = "e8f3a2b1c9d8e7f6a5b4c3d2a1b0c9d8e7f6a5b4c3d2a1b0c9d8e7f6a5b4c3d2"
    
class MongoDBCollections:
    
    """
    This class defines constants representing the names of MongoDB collections and specific document identifiers
    used within the application.
    """
    
    BLACKLISTED_TOKENS_COLLECTION = 'blacklisted_tokens'
    WHITELISTED_TOKENS_COLLECTION = 'whitelisted_tokens'
    AGREE_TERMS_AND_CONDITIONS_COLLECTION = 'agree_terms_and_conditions'
    
    CONFIGURATIONS_COLLECTION = 'configurations'
    SUBSCRIPTION_MASTER_MONGO_ID = "subscription_master"
    
    VAULT_TOKEN_EXPIRY_ID = "vault_token_expiry"
    NAKSHATRA_SEQUENCE_ID = "nakshatra_sequence"
    NAVTARA_TEXT_ID = "navtara_text"
    NAVTARA_CHART_MATRIX_ID = "navtara_chart_matrix"
    
    USER_DEVICE_TOKENS_COLLECTION = 'user_device_tokens'
    USER_COLLECTION = 'registered_users'
    USER_PROFILE_COLLECTION = 'user_profiles'
    
    WORLD_CITIES_COLLECTION = 'world_cities'
    
    HOROSCOPE_CHART_COLLECTION = "horoscope_chart"
    HOROSCOPE_NAKSHATRA_PREDICTION_COLLECTION = "horoscope_nakshatra_prediction"
    HOROSCOPE_SUB_TOPICAL_PREDICTION_COLLECTION = "horoscope_sub_topical_prediction"
    HOROSCOPE_INSIGHTS_SUB_TOPICAL_PREDICTION_COLLECTION = "horoscope_insights_sub_topical_prediction"

    PLANETARY_POSITIONS_BIRTH_COLLECTION = "planetary_positions_birth"
    PLANETARY_POSITIONS_CURRENT_COLLECTION = "planetary_positions_current"
    
    NOTIFICATIONS_COLLECTION = 'notifications'
    
    CHATBOT_RESPONSE_REPORTS_AS_INAPPROPRIATE_COLLECTION = 'chatbot_response_reports_as_inappropriate'

    BANNERS_CONFIG = "banners_config"
    

class KeyDBConstants:
    """
    This class defines constants for KeyDB.
    """
    DB_INDEX = 2
    SUBSCRIPTION_MASTER_KEY = "subscription_master"