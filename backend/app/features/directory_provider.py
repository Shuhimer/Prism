"""Deployment-owned organization directory providers, independent of Prism authorization."""
from functools import lru_cache
from http.client import HTTPConnection, HTTPSConnection
from importlib import metadata
import json
import logging
import os
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

Operation = Literal["people", "units", "resolve"]
Name = Annotated[str, Field(min_length=1, max_length=200)]
Cursor = Annotated[str, Field(min_length=1, max_length=512)]
MAX_RESPONSE_BYTES = 1024 * 1024
ENTRY_POINT_GROUP = "prism.directory.v1"
logger = logging.getLogger(__name__)


class DirectoryItem(BaseModel):
    # The public API only exposes these fields even if an internal service returns more.
    model_config = ConfigDict(strict=True, extra="ignore")


class Person(DirectoryItem):
    subject: Name
    display_name: Name
    unit_name: Name | None = None


class Unit(DirectoryItem):
    id: Name
    name: Name


class DirectoryPage(DirectoryItem):
    items: Annotated[list, Field(max_length=100)]
    next_cursor: Cursor | None = None


@lru_cache(maxsize=8)
def _load_plugin(name):
    matches = list(metadata.entry_points(group=ENTRY_POINT_GROUP, name=name))
    if len(matches) != 1:
        raise ValueError("Expected one installed directory provider")
    query = matches[0].load()
    if not callable(query):
        raise TypeError("Directory provider must be callable")
    return query


def _http_query(operation, request):
    url = urlsplit(os.environ.get("PRISM_DIRECTORY_URL", ""))
    if (url.scheme not in {"https", "http"} or not url.hostname or url.username is not None
            or url.password is not None or url.query or url.fragment):
        raise ValueError("Invalid directory service URL")
    timeout = float(os.environ.get("PRISM_DIRECTORY_TIMEOUT_SECONDS", "60"))
    if not 0 < timeout <= 300:
        raise ValueError("Directory connection timeout is outside the supported range")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    token = os.environ.get("PRISM_DIRECTORY_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    transport = HTTPSConnection if url.scheme == "https" else HTTPConnection
    connection = transport(url.hostname, url.port, timeout=timeout)
    try:
        path = f"{url.path.rstrip('/')}/v1/{operation}"
        connection.request("POST", path, json.dumps(request).encode("utf-8"), headers)
        with connection.getresponse() as response:
            if response.status != 200:
                raise ValueError("Directory provider returned an unsuccessful response")
            data = response.read(MAX_RESPONSE_BYTES + 1)
            if len(data) > MAX_RESPONSE_BYTES:
                raise ValueError("Directory provider response is too large")
        return json.loads(data)
    finally:
        connection.close()


def external_query(operation: Operation, *, workspace: str, actor: str, purpose: str, board_id: str,
                   params: dict) -> dict | None:
    """Return the external page or None when the built-in directory is configured."""
    provider = os.environ.get("PRISM_DIRECTORY_PROVIDER", "local")
    if provider == "local":
        return None
    request = {"workspace": workspace, "actor": actor, "purpose": purpose,
               "board_id": board_id, "params": params}
    try:
        if operation not in {"people", "units", "resolve"}:
            raise ValueError("Unknown directory operation")
        query = _http_query if provider == "http" else _load_plugin(provider)
        page = DirectoryPage.model_validate(query(operation, request))
        count_limit = len(params["subjects"]) if operation == "resolve" else min(params.get("limit", 30), 30)
        if len(page.items) > count_limit or (operation == "resolve" and page.next_cursor is not None):
            raise ValueError("Invalid directory page size or cursor")
        item_type = Unit if operation == "units" else Person
        items = [item_type.model_validate(item).model_dump(exclude_none=True) for item in page.items]
        identifiers = {item["id" if operation == "units" else "subject"] for item in items}
        if len(identifiers) != len(items):
            raise ValueError("Duplicate directory identifiers")
        if operation == "resolve" and not identifiers.issubset(params["subjects"]):
            raise ValueError("Directory returned an unrequested subject")
        return {"items": items, "next_cursor": page.next_cursor}
    except Exception as exc:
        # Provider errors can contain credentials, user searches, or raw directory rows.
        logger.warning("Directory %s failed (%s)", operation, type(exc).__name__)
        raise HTTPException(503, "Organization directory unavailable.") from None
