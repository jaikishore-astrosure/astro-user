from common.services.mongo import MongoDBServiceManager
from config import MongoDBDocuments
from django.conf import settings

def save_or_get_user_device_token(token, user_id=None, user_type="user", platform_type='android', device_type='mobile', language="ar"):
    user_device_token_collection = MongoDBDocuments.USER_DEVICE_TOKENS_COLLECTION
    
    db_name = settings.MONGODB_PRIMARY_DB_NAME

    mongodb_manager = MongoDBServiceManager(db_name=db_name)
    device_data = {
        "user_id": user_id,
        "platform_type": platform_type,
        "device_type": device_type,
        "user_type": user_type,
        "language": language
    }
    document = mongodb_manager.read_document(collection_name=user_device_token_collection, query={"_id": token, "platform_type": platform_type, "device_type": device_type})
    if document:
        mongodb_manager.update_document(collection_name=user_device_token_collection, query={"_id": token}, update_data={
            **device_data
        })
        return document
    document = mongodb_manager.create_document(collection_name=user_device_token_collection, query={
        "_id": token,
        **device_data
    }, extra_indexing=["user_id", "platform_type", "device_type", "user_type"])
    return document


def check_user_exists(email, mobile_number, username=None, login_type=None, is_social_login=False):
    user_collection = MongoDBDocuments.USER_COLLECTION
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)

    queries = [{"email": email}]

    if is_social_login:
        queries = [{"username": username}, {"login_type": login_type}]
    
    if login_type == "mobile_number":
        queries = [{"mobile_number": mobile_number}]

    document = mongodb_manager.read_document(collection_name=user_collection, query={"$or": queries})        

    # return document if document and document.get("username") not in ["", None] else None
    return document if document else None

def fetch_user_profile(user_id, remove_unnecessary_fields=False):
    mongodb_service_manager_object = MongoDBServiceManager()
    user_profiles_collection = MongoDBDocuments.USER_PROFILE_COLLECTION
    
    document = mongodb_service_manager_object.read_document(collection_name=user_profiles_collection, query={"user_id": str(user_id)})
    if remove_unnecessary_fields:
        del document["_id"]
        del document["created_at"]
        del document["updated_at"]
        
    return document

def create_user(payload):
    user_collection = MongoDBDocuments.USER_COLLECTION
    
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)
    document = mongodb_manager.create_document(collection_name=user_collection, query=payload)
    return document

def create_user_profile(payload):
    user_profiles_collection = MongoDBDocuments.USER_PROFILE_COLLECTION
    
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)
    document = mongodb_manager.create_document(collection_name=user_profiles_collection, query=payload)
    return document

def update_user(user_id, payload):
    user_collection = MongoDBDocuments.USER_COLLECTION
    
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)
    document = mongodb_manager.update_document(collection_name=user_collection, query={"_id": user_id}, update_data=payload)
    return document
