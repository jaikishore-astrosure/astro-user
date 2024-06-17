class ConstantsHi:
    
    """
    This class defines various constants used throughout the application..
    """

    OTP_BLOCK_ERROR_MESSAGE_VALUE = "गलत OTP कई बार दर्ज किया गया। {0} के बाद पुनः प्रयास करें"

    OTP_FAILED_ONE = "माफ़ करें, यह काम नहीं किया। कृपया फिर से प्रयास करें।"
    OTP_FAILED_TWO_THREE = "OTP पुनः भेजा गया {0}/{1} बार"
    OTP_FAILED_FOUR = OTP_FAILED_TWO_THREE + ". यह OTP का अंतिम प्रयास होगा। इसे सफल बनाएं!"
    OTP_FAILED_BLOCKED = OTP_FAILED_TWO_THREE + ". अब आप {2} घंटों के लिए अवरुद्ध हैं।"
    
    EMAIL_SUBJECT_TEXT = "AstroKure खाता सत्यापन के लिए OTP"
    
    SMS_SUBJECT_TEXT = "AstroKure खाता सत्यापन के लिए OTP"
    SMS_BODY_TEXT = "आपका AstroKure लॉगिन OTP है: {otp_code}. इस OTP को किसी के साथ साझा न करें। AstroKure को चुनने के लिए धन्यवाद।"
