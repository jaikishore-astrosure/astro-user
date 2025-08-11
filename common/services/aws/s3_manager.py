import boto3
from botocore.exceptions import NoCredentialsError, PartialCredentialsError

from django.conf import settings

import sys
import os
from uuid import uuid4

class S3ServiceManager:
    def __init__(self, aws_access_key=settings.AWS_ACCESS_KEY_ID, aws_secret_key=settings.AWS_SECRET_ACCESS_KEY, bucket_name=settings.AWS_S3_BUCKET_NAME):
        self.s3 = boto3.client(
            's3',
            aws_access_key_id=aws_access_key,
            aws_secret_access_key=aws_secret_key
        )
        self.bucket_name = bucket_name
        
    def put_file(self, file_data, object_name, content_type='image/jpeg'):
        try: # Upload the file to S3
            self.s3.put_object(
                Bucket=self.bucket_name,
                Key=object_name,
                Body=file_data,
                ContentType=content_type
            )
            return True
        except FileNotFoundError:
            return False
        except NoCredentialsError:
            return False
        except Exception as e:
            print(f"Error uploading image: {e}")
            return None
            
    def put_video_file(self, file_data, object_name):
        try: # Upload the image to S3
            self.s3.upload_file(
                file_data, 
                self.bucket_name, 
                object_name
            )

            # self.s3.put_object(  
            #     Bucket=self.bucket_name,
            #     Key=object_name,
            #     Body=file_path,
            #     ContentType=content_type  # Replace with the appropriate content type for your image
            # )
            return True
        except FileNotFoundError:
            return False
        except NoCredentialsError:
            return False
        except Exception as e:
            print(f"Error uploading image: {e}")
            return None
    
    def upload_feedback_attachment(self, profile_id, image_name, image_data, content_type):
        try:
            random_string = self.generate_random_id()
            # Ensure image_name has an extension for proper file handling
            if '.' not in image_name:
                # Default to .png if no extension, or infer from content_type if possible
                if 'png' in content_type:
                    image_name += '.png'
                elif 'jpeg' in content_type:
                    image_name += '.jpeg'
                elif 'jpg' in content_type:
                    image_name += '.jpg'
                else:
                    image_name += '.bin' # Fallback for unknown binary

            object_name = f"{settings.AWS_S3_FEEDBACK_ATTACHMENTS_UPLOAD_PATH}{profile_id}_{random_string}_{image_name}"
            success = self.put_file(image_data, object_name, content_type)
            if success:
                return f"{settings.AWS_S3_CUSTOM_DOMAIN}/{object_name}"
            return None
        except Exception as e:
            self.traceback_print(e)
            return None
    
    def delete_file(self, object_name):
        try: # Delete the object from the S3 bucket
            self.s3.delete_object(
                Bucket=self.bucket_name,
                Key=object_name
            )
            print(f"Image '{object_name}' deleted from S3 bucket '{self.bucket_name}' successfully!")
            return True
        except FileNotFoundError:
            return False
        except NoCredentialsError:
            return False
        except Exception as e:
            print(f"Error deleting image: {e}")
            return None
    
    def fetch_file(self, file_name):
        try:
            file_url = f"{settings.AWS_S3_CUSTOM_DOMAIN}/{file_name}"
            # file_url = settings.AWS_S3_CUSTOM_DOMAIN.format(bucket_name=self.bucket_name, file_name=file_name)
            return file_url
        except Exception as e:
            print(f"Error fetching file: {str(e)}")
            return None

    def generate_filename(self, filename='image.png'):
        ext = filename.split('.')[-1]
        filename = '{}.{}'.format(self.generate_random_id(), ext)
        return filename
    
    def generate_random_id(self):
        filename = '{}'.format(uuid4().hex)
        return filename
    
    def save_file(self, file_path, file_object):
        try:
            # Save file on file_path location
            with open(file_path, "wb") as f:
                f.write(file_object)
            return True
        except Exception as e:
            self.traceback_print(e)
            return None
        
    def terminate_file(self, file_path):
        try:
            # If file exists, delete it.
            if os.path.isfile(file_path):
                os.remove(file_path)
                return True
            else:
                # If it fails, inform the user.
                print("Error: %s file not found" % file_path)
                return False
        except Exception as e:
            self.traceback_print(e)
            return None
    
    def traceback_print(self, e):
        exc_type, _, exc_tb = sys.exc_info()
        fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
        print("*"*50, "\n Exception : {0}, \n exception type : {1} \n file name : {2} \n line number {3} \n".format(str(e), exc_type, fname, exc_tb.tb_lineno), "*"*50)
