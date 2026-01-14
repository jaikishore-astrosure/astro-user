from config.constants import MongoDBCollections
from pymongo import MongoClient, ASCENDING, DESCENDING, ReturnDocument, UpdateOne, UpdateMany
from gridfs import GridFS
from django.conf import settings
from datetime import datetime
from django.utils import timezone
import motor.motor_asyncio
import logging

logger = logging.getLogger(__name__)


class MongoDBServiceManager:
    def __init__(self, connection_string=settings.MONGODB, db_name=settings.MONGODB_PRIMARY_DB_NAME):
        self.client = MongoClient(
            connection_string, **settings.MONGODB_OPTIONS)  # Synchronous client
        self.async_client = motor.motor_asyncio.AsyncIOMotorClient(
            connection_string, **settings.MONGODB_OPTIONS)  # Asynchronous client
        self.db = self.client[db_name]
        self.async_db = self.async_client[db_name]

    def __del__(self):
        try:
            self.client.close()
        except Exception:
            pass

    # --- Synchronous methods ---
    def create_document(self, collection_name, document, extra_indexing=[], insert_many=False):
        collection = self.db[collection_name]
        current_time = timezone.now()

        if insert_many and isinstance(document, list):
            for each in document:
                each['created_at'] = current_time
                each['updated_at'] = current_time
            result = collection.insert_many(document)
        else:
            document['created_at'] = current_time
            document['updated_at'] = current_time
            result = collection.insert_one(document)

        collection.create_index([('created_at', DESCENDING)])
        collection.create_index([('updated_at', DESCENDING)])

        for each in extra_indexing:
            collection.create_index([(f"{each}", DESCENDING)])

        return result.inserted_id if not insert_many else "OK"

    def read_document(self, collection_name, query, projection=None):
        collection = self.db[collection_name]
        document = collection.find_one(query, projection)
        return document

    def update_document(self, collection_name, query, update_data, upsert=False, update_many=False):
        collection = self.db[collection_name]
        update_data['updated_at'] = datetime.now()

        if collection_name is MongoDBCollections.USER_PROFILE_COLLECTION or collection_name is MongoDBCollections.USER_COLLECTION:
            logger.debug(f"[UPDATE QUERY] Updating document in {collection_name} with query: {query}, update_data: {update_data}, upsert: {upsert}, update_many: {update_many}")

        if update_many:
            result = collection.update_many(
                query, {'$set': update_data}, upsert=upsert)
        else:
            result = collection.update_one(
                query, {'$set': update_data}, upsert=upsert)
        return result.modified_count

    def update_and_return_modified(self, collection_name, query, update_data):
        collection = self.db[collection_name]
        update_data['updated_at'] = datetime.now()

        if collection_name is MongoDBCollections.USER_PROFILE_COLLECTION or collection_name is MongoDBCollections.USER_COLLECTION:
            logger.debug(f"[UPDATE QUERY] Updating and returning modified document in {collection_name} with query: {query}, update_data: {update_data}")

        result = collection.find_one_and_update(
            query, {'$set': update_data}, return_document=ReturnDocument.AFTER)
        return result

    def delete_document(self, collection_name, query):
        collection = self.db[collection_name]
        logger.debug(f"[DELETE QUERY] Deleting document from {collection_name} with query: {query}")
        result = collection.delete_one(query)
        return result.deleted_count

    def delete_multiple_documents(self, collection_name, query):
        """
        Deletes multiple documents from the specified collection based on the provided query.

        :param collection_name: The name of the collection from which to delete documents
        :param query: The query to filter the documents to be deleted
        :return: The number of documents deleted
        """
        collection = self.db[collection_name]
        logger.debug(f"[DELETE QUERY] Deleting multiple documents from {collection_name} with query: {query}")
        result = collection.delete_many(query)
        return result.deleted_count

    def get_document_count(self, collection_name, filters=dict({})):
        collection = self.db[collection_name]
        documents = collection.count_documents(filters)
        return documents

    def list_documents(self, collection_name, filters=dict({}), projection=None, order_by=None, order_type='DESC', skip_count=None, page_size=None, external_count=False, limit=None):
        collection = self.db[collection_name]
        if projection:
            documents = collection.find(filters, projection)
        else:
            documents = collection.find(filters)
        total_document_count = 0

        if external_count:
            count_documents = documents.clone()
            total_document_count = len(list(count_documents))

        if order_by:
            documents = documents.sort(
                order_by, DESCENDING if order_type == 'DESC' else ASCENDING)

        if skip_count:
            documents = documents.skip(skip_count)
        if limit:
            documents = documents.limit(limit)
        if page_size:
            documents = documents.limit(page_size)

        if external_count:
            return list(documents), total_document_count
        return list(documents)

    def list_documents_with_aggregate(
        self,
        collection_name,
        pipeline=None,
        filters={},
        projection_excludes=[],
        projection_includes=[],
        order_by=None,
        order_type=None,
        skip_count=None,
        page_size=10
    ):
        self.collection_name = collection_name
        collection = self.db[collection_name]
        project = {}
        pipeline = pipeline if pipeline else []
        if projection_excludes or projection_includes:
            projection_dict = {}
            for field in projection_excludes:
                projection_dict[field] = 0
            for field in projection_includes:
                projection_dict[field] = 1
            project = {"$project": {**projection_dict}}

        if skip_count:
            pipeline.append({"$skip": skip_count})
            pipeline.append({"$limit": page_size})

        if project:
            pipeline.append(project)
        if filters:
            pipeline.append({"$match": filters})

        if order_by:
            pipeline.append(
                {"$sort": {order_by: (DESCENDING if order_type == "DESC" else ASCENDING)}})
        documents = collection.aggregate(pipeline)
        return list(documents)

    def bulk_write(self, collection_name, operations):
        """
        Perform bulk write operations on a MongoDB collection.

        :param collection_name: The name of the collection to perform operations on.
        :param operations: List of operations to be performed.
                            Each operation is a dictionary specifying the type of operation and its details.
        :return: Result of the bulk write operation.
        """
        collection = self.db[collection_name]
        result = collection.bulk_write(operations)
        return result

    def count_documents(self, collection_name, query=None):
        """
        Counts the number of documents in a collection based on the provided query.

        :param collection_name: The name of the collection to query.
        :param query: The query to filter documents (default is None, which counts all documents).
        :return: The count of documents matching the query.
        """
        collection = self.db[collection_name]
        query = query if query else {}
        document_count = collection.count_documents(query)
        return document_count

    def disconnect(self):
        self.client.close()

    # --- Asynchronous methods ---

    async def create_document_async(self, collection_name, document, extra_indexing=[], insert_many=False):
        collection = self.async_db[collection_name]
        current_time = datetime.now()

        if insert_many and isinstance(document, list):
            for each in document:
                each['created_at'] = current_time
                each['updated_at'] = current_time
            result = await collection.insert_many(document)
        else:
            document['created_at'] = current_time
            document['updated_at'] = current_time
            result = await collection.insert_one(document)

        await collection.create_index([('created_at', DESCENDING)])
        await collection.create_index([('updated_at', DESCENDING)])

        for each in extra_indexing:
            await collection.create_index([(f"{each}", DESCENDING)])

        return result.inserted_id if not insert_many else "OK"

    async def read_document_async(self, collection_name, query, projection={}):
        collection = self.async_db[collection_name]
        document = await collection.find_one(query, projection)
        return document

    async def update_document_async(self, collection_name, query, update_data, upsert=False):
        collection = self.async_db[collection_name]
        update_data['updated_at'] = datetime.now()

        if collection_name is MongoDBCollections.USER_PROFILE_COLLECTION or collection_name is MongoDBCollections.USER_COLLECTION:

            logger.debug(f"[UPDATE QUERY] Updating document in {collection_name} with query: {query}, update_data: {update_data}, upsert: {upsert}")

        result = await collection.update_one(query, {'$set': update_data}, upsert=upsert)
        return result.modified_count

    async def update_and_return_modified_async(self, collection_name, query, update_data):
        collection = self.async_db[collection_name]
        update_data['updated_at'] = datetime.now()

        if collection_name is MongoDBCollections.USER_PROFILE_COLLECTION or collection_name is MongoDBCollections.USER_COLLECTION:
            logger.debug(f"[UPDATE QUERY] Updating document in {collection_name} with query: {query}, update_data: {update_data}")

        result = await collection.find_one_and_update(query, {'$set': update_data}, return_document=ReturnDocument.AFTER)
        return result

    async def delete_document_async(self, collection_name, query):
        collection = self.async_db[collection_name]
        logger.debug(f"[DELETE QUERY] Deleting document async from {collection_name} with query: {query}")
        result = await collection.delete_one(query)
        return result.deleted_count

    async def list_documents_async(self, collection_name, filters=dict({}), projection=None, order_by=None, order_type='DESC', skip_count=None, page_size=None, external_count=False, limit=None):
        collection = self.async_db[collection_name]
        if projection:
            documents = collection.find(filters, projection)
        else:
            documents = collection.find(filters)
        total_document_count = 0

        if external_count:
            count_documents = documents.clone()
            total_document_count = len(await count_documents.to_list(None))

        if order_by:
            documents = documents.sort(
                order_by, DESCENDING if order_type == 'DESC' else ASCENDING)

        if skip_count:
            documents = documents.skip(skip_count)
        if limit:
            documents = documents.limit(limit)
        if page_size:
            documents = documents.limit(page_size)

        if external_count:
            return await documents.to_list(None), total_document_count
        return await documents.to_list(None)

    async def delete_multiple_document_async(self, collection_name, query):
        collection = self.async_db[collection_name]
        logger.debug(f"[DELETE QUERY] Deleting multiple documents async from {collection_name} with query: {query}")
        result = await collection.delete_many(query)
        return result.deleted_count

    async def get_document_count_async(self, collection_name, filters=dict({})):
        collection = self.async_db[collection_name]
        documents = await collection.count_documents(filters)
        return documents

    async def list_documents_with_aggregate_async(
        self,
        collection_name,
        pipeline=None,
        filters={},
        projection_excludes=[],
        projection_includes=[],
        order_by=None,
        order_type=None,
        skip_count=None,
        page_size=10
    ):
        self.collection_name = collection_name
        collection = self.async_db[collection_name]
        project = {}
        pipeline = pipeline if pipeline else []
        if projection_excludes or projection_includes:
            projection_dict = {}
            for field in projection_excludes:
                projection_dict[field] = 0
            for field in projection_includes:
                projection_dict[field] = 1
            project = {"$project": {**projection_dict}}

        if skip_count:
            pipeline.append({"$skip": skip_count})
            pipeline.append({"$limit": page_size})

        if project:
            pipeline.append(project)
        if filters:
            pipeline.append({"$match": filters})
        if order_by:
            pipeline.append(
                {"$sort": {order_by: (DESCENDING if order_type == "DESC" else ASCENDING)}})
        documents = collection.aggregate(pipeline)
        return await documents.to_list(None)

    async def disconnect_async(self):
        self.async_client.close()


class GridFSServiceManager:
    def __init__(self, connection_string=settings.MONGODB, db_name=settings.MONGODB_PRIMARY_DB_NAME):
        self.client = MongoClient(connection_string)
        self.db = self.client[db_name]
        self.fs = GridFS(self.db)

    def upload_file(self, data, filename, is_file_path=False):
        if is_file_path:
            with open(data, 'rb') as file:
                file_id = self.fs.put(file, filename=filename)
        else:
            file_id = self.fs.put(data, filename=filename)
        return file_id

    def get_file(self, file_id):
        file = self.fs.get(file_id)
        return file

    def download_file(self, file_id, destination_path):
        with open(destination_path, 'wb') as file:
            file_obj = self.fs.get(file_id)
            file.write(file_obj.read())

    def update_file(self, file_id, file_path):
        with open(file_path, 'rb') as file:
            self.fs.delete(file_id)
            updated_file_id = self.fs.put(file, _id=file_id)
        return updated_file_id

    def delete_file(self, file_id):
        self.fs.delete(file_id)

    def list_files(self):
        files = self.fs.find()
        return [file.filename for file in files]

    def disconnect(self):
        self.client.close()
