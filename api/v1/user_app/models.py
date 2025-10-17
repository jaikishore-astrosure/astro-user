from django.conf import settings
from common.services import (
    MongoDBServiceManager
)

from config import MongoDBCollections
from common.utils import (
    get_traceback_str)

import time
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


class GlobalBannersModel:
    collection_name = MongoDBCollections.CONFIGURATIONS_COLLECTION

    @classmethod
    def get_banners_list(cls, projection={}, default_language=None):
        
        try:
            banners_config_id = MongoDBCollections.BANNERS_CONFIG
            
            query = {
                '_id': banners_config_id,
            }
                        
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
            get_traceback_str(e)
            return None
        finally:
            print('The try-except block is finished')
            mongo_db_client.disconnect()


class CouponModel:
    collection_name = MongoDBCollections.COUPONS_COLLECTION

    @classmethod
    def find_one(cls, query, projection={}):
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
            print(f'Error: {e}')
            print('Something went wrong')
            return None
        finally:
            mongo_db_client.disconnect()

    @classmethod
    def find_one_and_update(cls, query, update, max_attempts=3):
        for attempt in range(max_attempts):
            try:
                mongo_db_client = MongoDBServiceManager(db_name=settings.MONGODB_PRIMARY_DB_NAME)
                result = mongo_db_client.update_and_return_modified(
                    collection_name=cls.collection_name,
                    query=query,
                    update_data=update
                )
                return result
            except Exception as e:
                print(f'Error on attempt {attempt + 1}: {e}')
                if attempt < max_attempts - 1:
                    time.sleep(1)  # Wait for 1 second before retrying
                else:
                    print('Something went wrong after multiple attempts')
                    return None
            finally:
                mongo_db_client.disconnect()
         