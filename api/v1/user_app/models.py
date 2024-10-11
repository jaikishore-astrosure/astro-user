from django.conf import settings
from common.services import (
    MongoDBServiceManager
)

from config import MongoDBCollections

# Create your models here.

class WorldCitiesModel:
    collection_name = MongoDBCollections.WORLD_CITIES_COLLECTION

    

    @classmethod
    def get_location(cls, query, projection={}):
        
        try:
            
            if not projection:
                projection = {
                    '_id': 0
                }
            
            mongo_db_client = MongoDBServiceManager(db_name=settings.MONGODB_PRIMARY_DB_NAME)
            result = mongo_db_client.read_document(
                collection_name=cls.collection_name,
                query=query,
                projection=projection
            )
            
            return result
        except Exception as e:
            print('Error:', e)
            print('Something went wrong')
            # get_traceback_str(e)
            return None
        finally:
            print('The try-except block is finished')
            mongo_db_client.disconnect()
         
    @classmethod
    def save_location(cls, payload):
        
        try:
            
            mongo_db_client = MongoDBServiceManager(db_name=settings.MONGODB_PRIMARY_DB_NAME)
            result = mongo_db_client.create_document(
                collection_name=cls.collection_name,
                document=payload
            )
            
            return result
        except Exception as e:
            print('Error:', e)
            print('Something went wrong')
            # get_traceback_str(e)
            return None
        finally:
            print('The try-except block is finished')
            mongo_db_client.disconnect()
         