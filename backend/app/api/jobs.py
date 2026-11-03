"""HTTP representation of accepted durable jobs; no application bootstrap dependency."""
from fastapi.responses import JSONResponse
from ..cluster import repository


def enqueue(kind, payload, key=None):
    return JSONResponse(repository.submit(kind, payload, key), status_code=202)
