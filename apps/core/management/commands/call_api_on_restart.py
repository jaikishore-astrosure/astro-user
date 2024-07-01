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
            
            if get_language_config() and get_languages():
                pretty_print("Successfully command running")
                logger.info("Successfully called command")
            else:
                error_service_not_available = "Error: Something went wrong. while calling language service. May service not be available"
                pretty_print(error_service_not_available)
                logger.error(error_service_not_available)
        except requests.exceptions.RequestException as e:
            exception = f"Error: calling language service API: {e}"
            pretty_print(exception)
            logger.error(exception)
