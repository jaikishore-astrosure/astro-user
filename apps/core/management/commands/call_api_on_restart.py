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
                print("ERROR : Successfully called command")
            else:
                error_service_not_available = "Error: Something went wrong. while calling language service. May service not be available"
                print(error_service_not_available)
        except requests.exceptions.RequestException as e:
            exception = f"Error: calling language service API: {e}"
            print(exception)
