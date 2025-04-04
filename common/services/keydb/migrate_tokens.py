#!/usr/bin/env python3
"""
MongoDB to KeyDB Token Migration Script

This script migrates authentication tokens from MongoDB's WHITELISTED_TOKENS_COLLECTION
to KeyDB for improved performance and reliability.

Usage:
    python migrate_tokens.py [--dry-run] [--batch-size BATCH_SIZE] [--log-level {DEBUG,INFO,WARNING,ERROR}]

Options:
    --dry-run           Run in dry-run mode (no actual changes to KeyDB)
    --batch-size        Number of tokens to process in each batch (default: 100)
    --log-level         Set the logging level (default: INFO)
"""

import os
import sys
import time
import hashlib
import logging
import argparse
from datetime import datetime
from bson import ObjectId

# Add the project root to the Python path to allow imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../')))

# Django setup
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'astro_user_service.settings.dev')
django.setup()

from django.conf import settings
from common.services import MongoDBServiceManager, KeyDBServiceManager
from config import MongoDBCollections

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('token_migration.log')
    ]
)
logger = logging.getLogger('token_migration')


def generate_short_key(token, length=32):
    """Generate a short hash key for quick lookup"""
    return hashlib.sha256(token.encode()).hexdigest()[:length]


def is_token_expired(expiry_timestamp):
    """Check if a token is expired"""
    current_timestamp = int(time.time())
    return expiry_timestamp < current_timestamp


def migrate_token(token_doc, keydb_manager, dry_run=False):
    """
    Migrate a single token from MongoDB to KeyDB
    
    Args:
        token_doc: The token document from MongoDB
        keydb_manager: KeyDB service manager instance
        dry_run: If True, don't actually store the token
        
    Returns:
        bool: True if migration was successful, False otherwise
    """
    try:
        # Extract token data
        token = token_doc.get('token')
        user_id = str(token_doc.get('user_id'))
        expiry = token_doc.get('expiry')
        
        # Check if token is expired
        if is_token_expired(expiry):
            logger.info(f"Skipping expired token for user {user_id}")
            return False, "Token expired"
        
        # Generate short key
        short_key = generate_short_key(token)
        
        # Calculate TTL in seconds
        current_time = int(time.time())
        token_expiry_in_sec = expiry - current_time
        
        # Prepare token data
        token_data = {
            'id': user_id,
            'token': token,
            'created_at': token_doc.get('created_at', datetime.now()),
            'expiry': token_expiry_in_sec,
            'platform_type': token_doc.get('platform_type', 'unknown'),
            'device_type': token_doc.get('device_type', 'unknown')
        }
        
        if not dry_run:
            # Store token in KeyDB
            keydb_manager.store_jwt_token(
                user_id=user_id,
                short_key=short_key,
                token_data=token_data,
                token_expiry=token_expiry_in_sec
            )
            logger.info(f"Migrated token for user {user_id} (expires in {token_expiry_in_sec} seconds)")
        else:
            logger.info(f"[DRY RUN] Would migrate token for user {user_id} (expires in {token_expiry_in_sec} seconds)")
        
        return True, "Success"
    
    except Exception as e:
        logger.error(f"Error migrating token: {str(e)}")
        return False, str(e)


def migrate_tokens(batch_size=100, dry_run=False):
    """
    Main function to migrate all tokens from MongoDB to KeyDB
    
    Args:
        batch_size: Number of tokens to process in each batch
        dry_run: If True, don't actually store tokens
    """
    logger.info("Starting token migration from MongoDB to KeyDB")
    
    # Initialize MongoDB connection
    mongodb_manager = MongoDBServiceManager()
    
    try:
        # Get total count of tokens
        whitelisted_tokens_collection = MongoDBCollections.WHITELISTED_TOKENS_COLLECTION
        total_tokens = mongodb_manager.count_documents(
            collection_name=whitelisted_tokens_collection,
            query={}
        )
        
        logger.info(f"Found {total_tokens} tokens in MongoDB")
        
        # Initialize KeyDB connection
        keydb_manager = KeyDBServiceManager(db_index=settings.AUTH_DB_INDEX)
        
        # Initialize counters
        processed = 0
        migrated = 0
        skipped = 0
        failed = 0
        
        # Process tokens in batches
        for skip in range(0, total_tokens, batch_size):
            # Fetch a batch of tokens
            tokens = mongodb_manager.list_documents(
                collection_name=whitelisted_tokens_collection,
                filters={},
                skip_count=skip,
                limit=batch_size
            )
            
            # Process each token in the batch
            for token_doc in tokens:
                processed += 1
                
                # Migrate the token
                success, message = migrate_token(token_doc, keydb_manager, dry_run)
                
                # Update counters
                if success:
                    migrated += 1
                elif message == "Token expired":
                    skipped += 1
                else:
                    failed += 1
                
                # Log progress every 100 tokens
                if processed % 100 == 0:
                    logger.info(f"Progress: {processed}/{total_tokens} tokens processed")
            
            logger.info(f"Batch completed: {skip+1}-{min(skip+batch_size, total_tokens)}/{total_tokens}")
        
        # Log summary
        logger.info("Migration completed:")
        logger.info(f"Total tokens: {total_tokens}")
        logger.info(f"Processed: {processed}")
        logger.info(f"Migrated: {migrated}")
        logger.info(f"Skipped (expired): {skipped}")
        logger.info(f"Failed: {failed}")
        
    except Exception as e:
        logger.error(f"Migration failed: {str(e)}")
        raise
    
    finally:
        # Close MongoDB connection
        mongodb_manager.disconnect()


if __name__ == "__main__":
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Migrate tokens from MongoDB to KeyDB")
    parser.add_argument("--dry-run", action="store_true", help="Run in dry-run mode (no actual changes to KeyDB)")
    parser.add_argument("--batch-size", type=int, default=100, help="Number of tokens to process in each batch")
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"], default="INFO", help="Set the logging level")
    
    args = parser.parse_args()
    
    # Set logging level
    logger.setLevel(getattr(logging, args.log_level))
    
    # Run migration
    if args.dry_run:
        logger.info("Running in DRY RUN mode - no actual changes will be made to KeyDB")
    
    try:
        migrate_tokens(batch_size=args.batch_size, dry_run=args.dry_run)
    except Exception as e:
        logger.error(f"Migration failed: {str(e)}")
        sys.exit(1)
    
    logger.info("Migration script completed successfully")

## Usage example (not to be included in the service file itself):

# chmod +x common/services/keydb/migrate_tokens.py

# # Run in dry-run mode (no actual changes to KeyDB)
# python common/services/keydb/migrate_tokens.py --dry-run

# # Specify batch size (default is 100)
# python common/services/keydb/migrate_tokens.py --batch-size 200

# # Set logging level
# python common/services/keydb/migrate_tokens.py --log-level DEBUG

# # Combine options
# python common/services/keydb/migrate_tokens.py --dry-run --batch-size 50 --log-level INFO

# cat token_migration.log