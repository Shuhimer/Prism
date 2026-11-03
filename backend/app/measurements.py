"""Per-call elapsed time and process high-water RSS (not incremental query memory)."""
from functools import wraps
import resource
import sys
import time

def measured(function):
    @wraps(function)
    def wrapper(*args,**kwargs):
        start=time.perf_counter()
        result=function(*args,**kwargs)
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result['measurements']={'compute_ms':round((time.perf_counter()-start)*1000,3),
            'process_peak_rss_bytes':int(rss if sys.platform=='darwin' else rss*1024)}
        return result
    return wrapper
