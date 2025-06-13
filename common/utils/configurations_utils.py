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

   

