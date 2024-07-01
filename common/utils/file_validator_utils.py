
class FileExtensionsValidator:
    
    def __init__(self):
        pass
    
    @staticmethod
    def image_validate(filename):
        ALLOWED_IMAGE_EXTENSIONS = ["jpeg", "jpg", "png", "gif"]
        ext = filename.split('.')[-1]
        if ext in ALLOWED_IMAGE_EXTENSIONS:
            return True
        return False
    
    @staticmethod
    def video_validate(filename):
        ALLOWED_VIDEO_EXTENSIONS = ["mp4"]
        ext = filename.split('.')[-1]
        if ext in ALLOWED_VIDEO_EXTENSIONS:
            return True
        return False
        