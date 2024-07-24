from common.services.mongo import MongoDBServiceManager
from config import MongoDBCollections
from django.conf import settings
from bson import ObjectId

def save_or_get_user_device_token(token, user_id=None, user_type="customer", platform_type='android', device_type='mobile'):
    user_device_token_collection = MongoDBCollections.USER_DEVICE_TOKENS_COLLECTION
    
    db_name = settings.MONGODB_PRIMARY_DB_NAME

    mongodb_manager = MongoDBServiceManager(db_name=db_name)
    device_data = {
        "user_id": ObjectId(user_id),
        "platform_type": platform_type,
        "device_type": device_type,
        "user_type": user_type
    }
    
    document = mongodb_manager.read_document(collection_name=user_device_token_collection, query={"_id": token, "platform_type": platform_type, "device_type": device_type}, projection=None)
    
    if document:
        mongodb_manager.update_document(collection_name=user_device_token_collection, query={"_id": token}, update_data={
            **device_data
        })
        return document
    
    document = mongodb_manager.create_document(collection_name=user_device_token_collection, document={
        "_id": token,
        **device_data
    }, extra_indexing=["user_id", "platform_type", "device_type", "user_type"])
    
    return document


def check_user_exists(email, mobile_number, username=None, login_type=None, is_social_login=False):
    user_collection = MongoDBCollections.USER_COLLECTION
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)

    queries = [{"email": email}]

    if is_social_login:
        queries = [{"username": username}, {"login_type": login_type}]
    
    if login_type == "mobile_number":
        queries = [{"mobile_number": mobile_number}]

    query={"$or": queries}
    print('query: ', query)

    document = mongodb_manager.read_document(collection_name=user_collection, query=query, projection=None)        
    print('document: ', document)

    # return document if document and document.get("username") not in ["", None] else None
    return document if document else None

def fetch_user_profile(query, projection={}):
    mongodb_service_manager_object = MongoDBServiceManager()
    user_profiles_collection = MongoDBCollections.USER_PROFILE_COLLECTION
    
    document = mongodb_service_manager_object.read_document(collection_name=user_profiles_collection, query=query, projection=projection)
            
    return document

def create_user(payload):
    user_collection = MongoDBCollections.USER_COLLECTION
    
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)
    extra_indexing = ['mobile_number', 'email', 'is_active', 'login_type']
    document = mongodb_manager.create_document(collection_name=user_collection, document=payload, extra_indexing=extra_indexing)
    return document

def create_user_profile(payload):
    user_profiles_collection = MongoDBCollections.USER_PROFILE_COLLECTION
    
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)
    extra_indexing = ['user_id', 'email', 'is_active', 'default_language', 'date_of_birth', 'birth_time', 'latitude', 'longitude', 'birth_timezone', 'default_astrology', 'is_primary_profile']
    document = mongodb_manager.create_document(collection_name=user_profiles_collection, document=payload, extra_indexing=extra_indexing)
    return document

def update_user(user_id, payload):
    user_collection = MongoDBCollections.USER_COLLECTION
    
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)
    document = mongodb_manager.update_document(collection_name=user_collection, query={"_id": ObjectId(user_id)}, update_data=payload)
    return document


def deactivate_user(user_id):
    try:
        user_collection = MongoDBCollections.USER_COLLECTION
        user_profile_collection = MongoDBCollections.USER_PROFILE_COLLECTION
        
        mongodb_service_manager_object = MongoDBServiceManager()

        user_result = mongodb_service_manager_object.update_document(collection_name=user_collection, query={'_id': ObjectId(user_id), 'is_active': True}, update_data={'is_active': False})

        if not user_result:
            return False, "Invalid id."
        
        user_profile_result = mongodb_service_manager_object.update_document(collection_name=user_profile_collection, query={'user_id': user_id, 'is_active': True}, update_data={'is_active': False})
        
        if not user_profile_result:
            user_result = mongodb_service_manager_object.update_document(collection_name=user_collection, query={'_id': ObjectId(user_id)}, update_data={'is_active': True})
            
            return False, "Invalid id."
    except Exception as e:
        print('e: ', e)
        return False, 'Something went wrong'
    
    finally:
        mongodb_service_manager_object.disconnect()
    
    return True, "Successfully deactivated user"

