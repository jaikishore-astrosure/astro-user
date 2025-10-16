from common.services.mongo import MongoDBServiceManager
from config import MongoDBCollections
from django.conf import settings
from bson import ObjectId

def save_or_get_user_device_token(token, user_id=None, user_type="customer", platform_type='android', device_type='mobile'):
    """
    Save a user's device token to the database, or return the existing one.
    
    Args:
        token (str): The device token to save.
        user_id (str): The user's ID. Defaults to None.
        user_type (str): The type of user. Defaults to "customer".
        platform_type (str): The platform (android, ios, etc.). Defaults to 'android'.
        device_type (str): The type of device (mobile, desktop, etc.). Defaults to 'mobile'.
    
    Returns:
        A dict containing the saved document.
    """
    user_device_token_collection = MongoDBCollections.USER_DEVICE_TOKENS_COLLECTION
    
    db_name = settings.MONGODB_PRIMARY_DB_NAME

    mongodb_manager = MongoDBServiceManager(db_name=db_name)
    device_data = {
        "device_token": token,
        "user_id": ObjectId(user_id),
        "platform_type": platform_type,
        "device_type": device_type,
        "user_type": user_type
    }
    
    # document = mongodb_manager.read_document(collection_name=user_device_token_collection, query={"platform_type": platform_type, "device_type": device_type}, projection=None)
    
    # if document:
    #     mongodb_manager.update_document(collection_name=user_device_token_collection, query={"_id": token}, update_data={
    #         **device_data
    #     })
    #     return document
    
    document = mongodb_manager.create_document(collection_name=user_device_token_collection, document={
        **device_data
    }, extra_indexing=["user_id"])
    
    return document


def check_user_exists(email, mobile_number, username=None, login_type=None, is_social_login=False):
    """
    Checks if a user with the given email and/or mobile number exists in the database.

    Args:
        email (str): The email address of the user.
        mobile_number (str): The mobile number of the user.
        username (str): The username of the user. Defaults to None.
        login_type (str): The type of login (mobile_number, email, etc.). Defaults to None.
        is_social_login (bool): Whether the login is via social media. Defaults to False.

    Returns:
        The user document if the user exists, or None if not.
    """
    
    user_collection = MongoDBCollections.USER_COLLECTION
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)

    # query = {"email": email}
    query = {"email": {"$regex": f"^{email}$", "$options": "i"}}
    
    if is_social_login:
        queries = [{"username": username}, {"login_type": login_type}]
        query = {"$or": queries}  
    
    if login_type == "mobile_number":
        # query = {"mobile_number": mobile_number}
        query = {"$or": [{"mobile_number": int(mobile_number)}, {"mobile_number": str(mobile_number)}]}
    
    query["is_active"] = True

    document = mongodb_manager.read_document(collection_name=user_collection, query=query, projection=None)        

    # return document if document and document.get("username") not in ["", None] else None
    return document if document else None

def fetch_user_profile(query, projection={}):
    """
    Fetches a user profile based on the given query.

    Args:
        query (dict): The query to filter the user profile.
        projection (dict, optional): The projection to apply to the query. Defaults to {}.

    Returns:
        The user profile document if found, or None if not.
    """
    mongodb_service_manager_object = MongoDBServiceManager()
    user_profiles_collection = MongoDBCollections.USER_PROFILE_COLLECTION
    
    document = mongodb_service_manager_object.read_document(collection_name=user_profiles_collection, query=query, projection=projection)
            
    return document

async def fetch_user_profile_async(query, projection={}):
    """
    Fetches a user profile based on the given query.

    Args:
        query (dict): The query to filter the user profile.
        projection (dict, optional): The projection to apply to the query. Defaults to {}.

    Returns:
        The user profile document if found, or None if not.
    """
    mongodb_service_manager_object = MongoDBServiceManager()
    user_profiles_collection = MongoDBCollections.USER_PROFILE_COLLECTION
    
    document = await mongodb_service_manager_object.read_document_async(collection_name=user_profiles_collection, query=query, projection=projection)
            
    return document

def create_user(payload):
    """
    Creates a new user document in the database.

    Args:
        payload (dict): The user document to be created.

    Returns:
        The created user document.
    """
    user_collection = MongoDBCollections.USER_COLLECTION
    
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)
    # extra_indexing = ['mobile_number', 'email', 'is_active', 'login_type']
    document = mongodb_manager.create_document(collection_name=user_collection, document=payload)
    return document

def create_user_profile(payload):
    """
    Creates a new user profile document in the database.

    Args:
        payload (dict): The user profile document to be created.

    Returns:
        The created user profile document.
    """
    user_profiles_collection = MongoDBCollections.USER_PROFILE_COLLECTION
    
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)
    extra_indexing = ['user_id']
    document = mongodb_manager.create_document(collection_name=user_profiles_collection, document=payload, extra_indexing=extra_indexing)
    return document

def update_user(user_id, payload):
    """
    Updates an existing user document in the database.

    Args:
        user_id (str): The ID of the user to be updated.
        payload (dict): The user document to be updated.

    Returns:
        The updated user document.
    """
    user_collection = MongoDBCollections.USER_COLLECTION
    
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)
    document = mongodb_manager.update_document(collection_name=user_collection, query={"_id": ObjectId(user_id)}, update_data=payload)
    return document


def deactivate_user(user_id):
    """
    Deactivates a user with the given user ID.

    Args:
        user_id (str): The ID of the user to be deactivated.

    Returns:
        tuple: A tuple containing a boolean indicating whether the operation was successful and an appropriate error message.
    """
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


def fetch_user_subcription(query, projection={}):
    """
    Fetches a user profile based on the given query.

    Args:
        query (dict): The query to filter the user profile.
        projection (dict, optional): The projection to apply to the query. Defaults to {}.

    Returns:
        The user profile document if found, or None if not.
    """
    mongodb_service_manager_object = MongoDBServiceManager()
    user_profiles_collection = MongoDBCollections.USER_SUBSCRIPTION
    
    document = mongodb_service_manager_object.read_document(collection_name=user_profiles_collection, query=query, projection=projection)
            
    return document

def create_user_subscription(payload, subscription_end_timestamp):
    user_subscription_collection = MongoDBCollections.USER_SUBSCRIPTION
        
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)

    # Extract user_id from payload
    user_id = payload.get("user_id")
    if not user_id:
        raise ValueError("user_id is required in the payload.")

    # Convert user_id to MongoDB ObjectId if needed
    if isinstance(user_id, str):
        user_id = ObjectId(user_id)

    # Define filter to find existing document by user_id
    # filter_query = {"user_id": user_id}
    # payload['subscription_valid_till'] = subscription_end_timestamp
    # payload['subscription_status'] = 'active'
    # print(f"\n\n ==>> UPDATING USER SUBSCRIPTION payload: {payload}")

    # # Check if document exists
    # existing_document = mongodb_manager.read_document(user_subscription_collection, filter_query)
    
    # if existing_document:
    #     # # Document exists → Update it
    #     document = mongodb_manager.update_document(
    #         collection_name=user_subscription_collection, 
    #         query=filter_query, 
    #         update_data=payload  # Ensure only necessary fields are updated
    #     )
    # else:
    #     # Document does not exist → Create new one
    document = mongodb_manager.create_document(
        collection_name=user_subscription_collection, 
        document=payload
    )

    return document


def update_user_profile(find_query, update_query):
    user_collection = MongoDBCollections.USER_PROFILE_COLLECTION
    
    db_name = settings.MONGODB_PRIMARY_DB_NAME
    mongodb_manager = MongoDBServiceManager(db_name=db_name)
    document = mongodb_manager.update_document(collection_name=user_collection, query=find_query, update_data=update_query)
    return document

