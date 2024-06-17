
class ConstantsEn:
    
    """
    This class defines various constants used throughout the application..
    """

    OTP_BLOCK_ERROR_MESSAGE_VALUE = "Incorrect OTP entered multiple times. Try after {0}"

    OTP_FAILED_ONE = "Sorry, that didn't work. Please try again."
    OTP_FAILED_TWO_THREE = "OTP resent {0}/{1} times"
    OTP_FAILED_FOUR = OTP_FAILED_TWO_THREE + ". This will be the last attempt for an OTP. Make it count!"
    OTP_FAILED_BLOCKED = OTP_FAILED_TWO_THREE + ". You are now blocked for {2} hours."
    
    EMAIL_SUBJECT_TEXT = "AstroKure Account Verification OTP"
    
    SMS_SUBJECT_TEXT = "AstroKure Account Verification OTP"
    SMS_BODY_TEXT = "Your AstroKure login OTP is: {otp_code}. Do not share this OTP with anyone. Thank you for choosing AstroKure."
    