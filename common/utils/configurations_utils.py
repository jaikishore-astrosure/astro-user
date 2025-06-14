import logging
from django.conf import settings
from typing import Dict, Any

from common.services.mongo import MongoDBServiceManager
from common.services.keydb import KeyDBServiceManager
from config.constants import MongoDBCollections, KeyDBConstants

logger = logging.getLogger(__name__)


class ConfigurationsUtils:
    """
    Utility class for handling configurations.
    """
 
    @classmethod
    def update_subscription_master(cls, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Updates the subscription_master document in MongoDB and KeyDB.

        Args:
            data: The new data for subscription_master.

        Returns:
            A dictionary indicating success or failure.
        """
        try:
            # 1. Update in MongoDB
            # Ensure _id is not part of the $set data if it's already in the query
            data_to_set = data.copy()
            if "_id" in data_to_set:
                del data_to_set["_id"]

            mongo_client = MongoDBServiceManager(db_name=settings.MONGODB_PRIMARY_DB_NAME)
            collection = mongo_client.db[MongoDBCollections.CONFIGURATIONS_COLLECTION]
            mongo_update_result = collection.update_one(
                filter={"_id": MongoDBCollections.SUBSCRIPTION_MASTER_MONGO_ID},
                update={"$set": data_to_set},
                upsert=True  # Create the document if it doesn't exist
            )
            logger.info(f"MongoDB subscription_master update result: {mongo_update_result.raw_result}")

            if not mongo_update_result.acknowledged:
                logger.error("MongoDB subscription_master update was not acknowledged.")
                return {"success": False, "error": "MongoDB update not acknowledged"}

            # 2. Initialize KeyDB Service with specific DB index
            keydb_service = KeyDBServiceManager(db_index=KeyDBConstants.DB_INDEX)

            # 3. Delete from KeyDB
            keydb_service.delete(KeyDBConstants.SUBSCRIPTION_MASTER_KEY)
            logger.info(f"Deleted '{KeyDBConstants.SUBSCRIPTION_MASTER_KEY}' from KeyDB (DB {KeyDBConstants.DB_INDEX}).")

            # 4. Set again in KeyDB
            keydb_service.set(KeyDBConstants.SUBSCRIPTION_MASTER_KEY, data)
            logger.info(f"Set '{KeyDBConstants.SUBSCRIPTION_MASTER_KEY}' in KeyDB (DB {KeyDBConstants.DB_INDEX}) with new data.")

            return {"success": True, "message": "Subscription master updated successfully in MongoDB and KeyDB."}

        except Exception as e:
            logger.error(f"Error updating subscription_master: {str(e)}", exc_info=True)
            return {"success": False, "error": str(e)}

    @classmethod
    def get_subscription_master(cls, source: str = "mongodb") -> Dict[str, Any]:
        """
        Fetches the subscription_master document from the specified source.

        Args:
            source: The data source to read from ('mongodb' or 'keydb').
                    Defaults to 'mongodb'.

        Returns:
            A dictionary containing the subscription_master data or an error.
        """
        try:
            if source.lower() == "mongodb":
                mongo_client = MongoDBServiceManager(db_name=settings.MONGODB_PRIMARY_DB_NAME)
                collection = mongo_client.db[MongoDBCollections.CONFIGURATIONS_COLLECTION]
                data = collection.find_one({"_id": MongoDBCollections.SUBSCRIPTION_MASTER_MONGO_ID})
                if data:
                    # Convert ObjectId to string if necessary, or remove if not needed by client
                    if "_id" in data and not isinstance(data["_id"], str):
                        data["_id"] = str(data["_id"])
                    return {"success": True, "source": "MongoDB", "data": data}
                else:
                    logger.warning(f"Subscription master document not found in MongoDB with _id: {MongoDBCollections.SUBSCRIPTION_MASTER_MONGO_ID}")
                    return {"success": False, "source": "MongoDB", "error": "Document not found in MongoDB"}

            elif source.lower() == "keydb":
                keydb_service = KeyDBServiceManager(db_index=KeyDBConstants.DB_INDEX)
                data = keydb_service.get(KeyDBConstants.SUBSCRIPTION_MASTER_KEY)
                if data:
                    return {"success": True, "source": "KeyDB", "data": data}
                else:
                    logger.warning(f"Subscription master key '{KeyDBConstants.SUBSCRIPTION_MASTER_KEY}' not found in KeyDB (DB {KeyDBConstants.DB_INDEX}).")
                    return {"success": False, "source": "KeyDB", "error": "Key not found in KeyDB"}
            else:
                logger.error(f"Invalid source specified for get_subscription_master: {source}")
                return {"success": False, "error": "Invalid source specified. Choose 'mongodb' or 'keydb'."}

        except Exception as e:
            logger.error(f"Error fetching subscription_master from {source}: {str(e)}", exc_info=True)
            return {"success": False, "source": source, "error": str(e)}

