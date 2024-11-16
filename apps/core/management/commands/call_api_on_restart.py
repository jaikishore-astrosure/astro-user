from concurrent.futures import ThreadPoolExecutor #, as_completed
from django.core.management.base import BaseCommand
from icecream import ic as pretty_print

# from common.decorators import log_execution_time
# from common.utils import execution_timer

from common.utils import get_language_config, get_languages, get_configurations

import time

# import logging
# logger = logging.getLogger(__name__)

# Redirect output
# pretty_print.configureOutput(outputFunction=lambda msg: open('pretty_print_log.txt', 'a').write(msg + '\n'))

# # Define color codes
# RED = "\033[91m"
# GREEN = "\033[92m"
# DEFAULT = "\033[38;5;36m"
# RESET = "\033[0m"

# # Custom output function for IceCream
# def colored_output(msg):
#     if "error" in msg.lower() or "exception" in msg.lower() or "exc" in msg.lower():
#         return print(f"{RED}{msg}{RESET}")  # Red for errors
#     elif "success" in msg.lower() or "info" in msg.lower():
#         return print(f"{GREEN}{msg}{RESET}")  # Green for success
#     else:
#         return print(f"{DEFAULT}{msg}{RESET}")  # Default for everything else (msg)

# # Configure IceCream to use the custom output
# pretty_print.configureOutput(outputFunction=colored_output)

class Command(BaseCommand):
    help = 'Call a third-party API when the service restarts'

    def handle(self, *args, **kwargs):
        try:
            
            # Use ThreadPoolExecutor for concurrent API calls
            with ThreadPoolExecutor() as executor:
                # Submit tasks to executor
                executor.submit(get_language_config)
                executor.submit(get_languages)
                executor.submit(get_configurations)

            # start_time = time.time()
            # if get_language_config() and get_languages() and get_configurations():
            #     print("INFO : Successfully called command")
            # else:
            #     error_service_not_available = "Error: Something went wrong. while calling language service. May service not be available"
            #     print(error_service_not_available)
            
            # execution_timer(start_time, message="Line's of Code execution timer")
        except Exception as e:
            pretty_print(f"Error: Failed to call services on restart: {e}")
            