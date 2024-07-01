import logging
import time
from functools import wraps
from icecream import ic as pretty_print

# Set up logger
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# Log to console
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.DEBUG)
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)


def log_execution_time(func):
    @wraps(func)
    def wrapper(request, *args, **kwargs):
        start_time = time.time()
        # logger.debug(f"Start {func.__name__}")
        response = func(request, *args, **kwargs)
        end_time = time.time()
        duration = end_time - start_time
        milliseconds = int(duration * 1000)
        microseconds = int(duration * 1000000)
        
        log_execution_time = f" ===> TOTAL EXECUTION TIME :: {func.__name__} | " \
                    f"Start Time: {start_time} | " \
                    f"End Time: {end_time} | " \
                    f"Duration: {duration:4f} seconds, {milliseconds} milliseconds, {microseconds} microseconds"
                    
        pretty_print(log_execution_time)
        logger.debug(log_execution_time)
        
        return response
    return wrapper

