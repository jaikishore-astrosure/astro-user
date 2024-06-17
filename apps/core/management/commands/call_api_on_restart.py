from django.core.management.base import BaseCommand
import requests
from icecream import ic as pretty_print
import logging
logger = logging.getLogger(__name__)

from common.utils import get_language_config, get_languages

class Command(BaseCommand):
    help = 'Call a third-party API when the service restarts'

    def handle(self, *args, **kwargs):
        try:
            
            _ = get_language_config()
            _ = get_languages()
    
            pretty_print("Successfully command running")
            logger.info("Successfully called command")
        except requests.exceptions.RequestException as e:
            logger.error(f"Error calling third-party API: {e}")
