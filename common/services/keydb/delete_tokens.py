#!/usr/bin/env python3
"""
KeyDB Token Deletion Script

This script deletes authentication tokens from KeyDB that match a specific pattern.
It looks for keys in the format "auth_token_lookup:{16_char_key}:{user_id}" and deletes them,
while skipping keys where the middle part is 32 characters.

Usage:
    python delete_tokens.py [--dry-run] [--batch-size BATCH_SIZE] [--log-level {DEBUG,INFO,WARNING,ERROR}]

Options:
    --dry-run           Run in dry-run mode (no actual changes to KeyDB)
    --batch-size        Number of tokens to process in each batch (default: 100)
    --log-level         Set the logging level (default: INFO)
"""

import os
import sys
import time
import logging
import argparse
from datetime import datetime

# Add the project root to the Python path to allow imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../')))

# Django setup
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'astro_user_service.settings.dev')
django.setup()

from django.conf import settings
from common.services import KeyDBServiceManager

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('token_deletion.log')
    ]
)
logger = logging.getLogger('token_deletion')


def is_target_key(key):
    """
    Check if a key matches the target pattern with 16-character middle part.
    
    Args:
        key (str): The key to check
        
    Returns:
        bool: True if the key matches the target pattern, False otherwise
    """
    parts = key.split(':')
    if len(parts) != 3 or parts[0] != 'auth_token_lookup':
        return False
    
    # Check if middle part is exactly 16 characters
    if len(parts[1]) == 16:
        return True
    
    return False


def get_keys_to_delete(keydb_manager):
    """
    Get all keys matching the pattern 'auth_token_lookup:*' and filter them
    based on the middle part length.
    
    Args:
        keydb_manager: KeyDB service manager instance
        
    Returns:
        list: List of keys to delete
    """
    try:
        # Get all keys matching the pattern
        all_keys = keydb_manager.keys("auth_token_lookup:*")
        logger.info(f"Found {len(all_keys)} keys matching pattern 'auth_token_lookup:*'")
        
        # Filter keys based on middle part length
        keys_to_delete = [key for key in all_keys if is_target_key(key)]
        logger.info(f"Found {len(keys_to_delete)} keys with 16-character middle part")
        
        return keys_to_delete
    
    except Exception as e:
        logger.error(f"Error getting keys to delete: {str(e)}")
        raise


def delete_keys_in_batches(keydb_manager, keys, batch_size, dry_run):
    """
    Delete keys in batches to avoid performance issues.
    
    Args:
        keydb_manager: KeyDB service manager instance
        keys (list): List of keys to delete
        batch_size (int): Number of keys to process in each batch
        dry_run (bool): If True, don't actually delete the keys
        
    Returns:
        int: Number of keys deleted
    """
    total_keys = len(keys)
    deleted = 0
    skipped = 0
    
    for i in range(0, total_keys, batch_size):
        batch = keys[i:min(i+batch_size, total_keys)]
        batch_deleted = 0
        
        for key in batch:
            try:
                if not dry_run:
                    result = keydb_manager.delete(key)
                    if result:
                        batch_deleted += 1
                    else:
                        skipped += 1
                        logger.warning(f"Key not found or already deleted: {key}")
                else:
                    logger.info(f"[DRY RUN] Would delete key: {key}")
                    batch_deleted += 1
            except Exception as e:
                logger.error(f"Error deleting key {key}: {str(e)}")
                skipped += 1
        
        deleted += batch_deleted
        logger.info(f"Batch {i//batch_size + 1}/{(total_keys + batch_size - 1)//batch_size}: "
                    f"Processed {len(batch)} keys, deleted {batch_deleted}")
    
    return deleted, skipped


def delete_tokens(batch_size=100, dry_run=False):
    """
    Main function to delete tokens from KeyDB.
    
    Args:
        batch_size (int): Number of tokens to process in each batch
        dry_run (bool): If True, don't actually delete the tokens
    """
    logger.info("Starting token deletion from KeyDB")
    
    try:
        # Initialize KeyDB connection
        keydb_manager = KeyDBServiceManager(db_index=settings.AUTH_DB_INDEX)
        
        # Get keys to delete
        keys_to_delete = get_keys_to_delete(keydb_manager)
        total_keys = len(keys_to_delete)
        
        if total_keys == 0:
            logger.info("No keys found matching the criteria. Nothing to delete.")
            return
        
        # Delete keys in batches
        start_time = time.time()
        deleted, skipped = delete_keys_in_batches(keydb_manager, keys_to_delete, batch_size, dry_run)
        end_time = time.time()
        
        # Log summary
        logger.info("Deletion completed:")
        logger.info(f"Total keys matching criteria: {total_keys}")
        logger.info(f"Keys deleted: {deleted}")
        logger.info(f"Keys skipped: {skipped}")
        logger.info(f"Time taken: {end_time - start_time:.2f} seconds")
        
    except Exception as e:
        logger.error(f"Deletion failed: {str(e)}")
        raise


if __name__ == "__main__":
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Delete tokens from KeyDB")
    parser.add_argument("--dry-run", action="store_true", help="Run in dry-run mode (no actual changes to KeyDB)")
    parser.add_argument("--batch-size", type=int, default=100, help="Number of tokens to process in each batch")
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"], default="INFO", help="Set the logging level")
    
    args = parser.parse_args()
    
    # Set logging level
    logger.setLevel(getattr(logging, args.log_level))
    
    # Run deletion
    if args.dry_run:
        logger.info("Running in DRY RUN mode - no actual changes will be made to KeyDB")
    
    try:
        delete_tokens(batch_size=args.batch_size, dry_run=args.dry_run)
    except Exception as e:
        logger.error(f"Deletion failed: {str(e)}")
        sys.exit(1)
    
    logger.info("Token deletion script completed successfully")

## Usage example (not to be included in the service file itself):

# chmod +x common/services/keydb/delete_tokens.py

# # Run in dry-run mode (no actual changes to KeyDB)
# python common/services/keydb/delete_tokens.py --dry-run

# # Specify batch size (default is 100)
# python common/services/keydb/delete_tokens.py --batch-size 200

# # Set logging level
# python common/services/keydb/delete_tokens.py --log-level DEBUG

# # Combine options
# python common/services/keydb/delete_tokens.py --dry-run --batch-size 50 --log-level INFO

# # View logs
# cat token_deletion.log