"""Shared admission and JSON result handling for native query engines."""
import math
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException

SLOTS = threading.BoundedSemaphore(2)
QUEUE_WAIT_SECONDS = 120


@contextmanager
def query_slot(full_detail, *, timeout_seconds=None):
    wait = QUEUE_WAIT_SECONDS if timeout_seconds is None else min(QUEUE_WAIT_SECONDS, timeout_seconds)
    if not SLOTS.acquire(timeout=wait):
        raise HTTPException(503, full_detail)
    try:
        yield
    finally:
        SLOTS.release()


def clean(value, *, exact_decimals=False):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, Decimal):
        return str(value) if exact_decimals else float(value)
    if isinstance(value, datetime) and value.utcoffset() is not None:
        return value.astimezone(timezone.utc).isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    if isinstance(value, dict):
        return {key: clean(item, exact_decimals=exact_decimals) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(item, exact_decimals=exact_decimals) for item in value]
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    return value
