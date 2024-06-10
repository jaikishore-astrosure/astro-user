class ConstantsHi:
    
    """
    This class defines various constants used throughout the application..
    """

    VERSION = 1

    # OTP CONFIGURATION
    USER_BLOCK_TIMER_DURATION_MINUTES = 5

    OTP_TIMER_DURATION_SECONDS = 45
    OTP_MAX_TRIES = 5

    OTP_BLOCK_ERROR_MESSAGE_VALUE = "गलत OTP कई बार दर्ज किया गया। {0} के बाद पुनः प्रयास करें"

    OTP_FAILED_ONE = "अरे, यह काम नहीं किया। फिर से प्रयास करें?"
    OTP_FAILED_TWO_THREE = "OTP पुनः भेजा गया {0}/{1} बार"
    OTP_FAILED_FOUR = OTP_FAILED_TWO_THREE + ". यह OTP का अंतिम प्रयास होगा। इसे सफल बनाएं!"
    OTP_FAILED_BLOCKED = OTP_FAILED_TWO_THREE + ". अब आप {2} घंटों के लिए अवरुद्ध हैं।"

    # VAULT CONFIGURATION    
    VAULT_TOKEN_EXPIRY_ADVANCE_TIME = 30
    VAULT_TOKEN = None
    VAULT_TOKEN_EXPIRY = None
    APPROLE_LEASE_DURATION = None
    
    EMAIL_SUBJECT_TEXT = "AstroKure खाता सत्यापन के लिए OTP"
    
    SMS_SUBJECT_TEXT = "AstroKure लॉगिन OTP"
    SMS_BODY_TEXT = "आपका AstroKure लॉगिन OTP है: {otp_code}. इस OTP को किसी के साथ साझा न करें। AstroKure को चुनने के लिए धन्यवाद।"
