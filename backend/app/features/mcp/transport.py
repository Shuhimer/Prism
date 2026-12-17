"""Stateless Streamable HTTP transport for Prism's MCP tools."""

import hmac
import json
import logging
import os
import time

from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from ... import activity
from ..agent_support.recovery import HINTS
from ...cluster.context import enabled as cluster_enabled
from . import quota
from .registry import ANALYSIS_TOOL, allowed_names, call_tool, list_tools


router = APIRouter()
logger = logging.getLogger(__name__)
LATEST_VERSION = "2025-11-25"
DEFAULT_VERSION = "2025-03-26"
SUPPORTED_VERSIONS = {DEFAULT_VERSION, "2025-06-18", LATEST_VERSION}
MAX_BODY_BYTES = 1024 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024


def _json(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def _reply(request_id, result):
    body = _json({"jsonrpc": "2.0", "id": request_id, "result": result})
    if len(body) > MAX_RESPONSE_BYTES:
        raise ValueError("MCP response exceeds the size limit")
    return Response(body, media_type="application/json")


def _error(request_id, code, message, *, status=200, headers=None):
    body = _json({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})
    return Response(body, status_code=status, media_type="application/json", headers=headers)


def _require_access(request):
    if os.environ.get("PRISM_MCP_ENABLED") != "1":
        raise HTTPException(404, "Not found.")
    if "origin" in request.headers:
        raise HTTPException(403, "Origin is not allowed.")
    if cluster_enabled():
        return

    configured_token = os.environ.get("PRISM_MCP_TOKEN", "").encode("utf-8", "surrogateescape")
    credentials = request.headers.getlist("authorization")
    if len(configured_token) >= 32 and len(credentials) == 1:
        scheme, _, token = credentials[0].encode("latin-1").partition(b" ")
        if scheme.lower() == b"bearer" and hmac.compare_digest(token, configured_token):
            return
    raise HTTPException(401, "A valid MCP bearer token is required.", headers={"WWW-Authenticate": "Bearer"})


def _accepts_json(values):
    if not values:
        return True
    specificity = {"*/*": 0, "application/*": 1, "application/json": 2}
    best = (-1, 0.0)
    for entry in ",".join(values).split(","):
        media_type, *parameters = entry.split(";")
        rank = specificity.get(media_type.strip().lower())
        if rank is None:
            continue
        quality = 1.0
        for parameter in parameters:
            name, _, value = parameter.partition("=")
            if name.strip().lower() == "q":
                try:
                    quality = float(value)
                except ValueError:
                    quality = 0.0
        best = max(best, (rank, quality if 0 < quality <= 1 else 0.0))
    return best[1] > 0


def _reject_constant(_):
    raise ValueError("Invalid JSON constant")


async def _read_message(request):
    length = request.headers.get("content-length")
    if length is not None:
        try:
            length = int(length)
        except ValueError:
            raise HTTPException(400, "Invalid Content-Length.") from None
        if length < 0:
            raise HTTPException(400, "Invalid Content-Length.")
        if length > MAX_BODY_BYTES:
            raise HTTPException(413, "MCP request is too large.")

    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BODY_BYTES:
            raise HTTPException(413, "MCP request is too large.")
        body.extend(chunk)
    return json.loads(body.decode("utf-8"), parse_constant=_reject_constant)


def _tool_result(name, arguments, allow_analysis, version):
    result = call_tool(name, arguments, allow_analysis=allow_analysis)
    tool_result = {"content": [{"type": "text", "text": _json(result)}]}
    if version != DEFAULT_VERSION:
        tool_result["structuredContent"] = result if isinstance(result, dict) else {"items": result}
    return tool_result


def _check_quota(request_id, operation):
    started = time.monotonic()
    try:
        retry_after = quota.reserve(submission=operation == ANALYSIS_TOOL)
    except Exception as exc:
        logger.error("MCP quota unavailable (%s)", type(exc).__name__)
        activity.safe_record("mcp", operation, "unavailable", int((time.monotonic() - started) * 1000))
        return _error(request_id, -32603, "MCP quota unavailable", status=503)
    if retry_after is not None:
        activity.safe_record("mcp", operation, "throttled", int((time.monotonic() - started) * 1000))
        return _error(request_id, -32000, "MCP quota exceeded", status=429, headers={"Retry-After": str(retry_after)})
    return None


@router.post("/api/mcp", include_in_schema=False)
async def mcp(request: Request):
    _require_access(request)
    content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if content_type != "application/json":
        raise HTTPException(415, "MCP requests require application/json.")
    if not _accepts_json(request.headers.getlist("accept")):
        raise HTTPException(406, "MCP responses require application/json.")

    version = request.headers.get("mcp-protocol-version", DEFAULT_VERSION)
    if version not in SUPPORTED_VERSIONS:
        raise HTTPException(400, "Unsupported MCP protocol version.")
    try:
        message = await _read_message(request)
    except (ValueError, RecursionError, ClientDisconnect):
        return _error(None, -32700, "Parse error", status=400)

    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return _error(None, -32600, "Invalid request", status=400)
    method = message["method"]
    params = message.get("params", {})
    if "id" not in message:
        if not isinstance(params, dict):
            return _error(None, -32600, "Invalid request", status=400)
        return Response(status_code=202)

    request_id = message["id"]
    if type(request_id) not in (int, str) or len(_json(request_id)) > 1024:
        return _error(None, -32600, "Invalid request ID", status=400)
    if not isinstance(params, dict):
        return _error(request_id, -32602, "Invalid params")
    if method == "initialize":
        requested = params.get("protocolVersion")
        if not isinstance(requested, str) or not requested:
            return _error(request_id, -32602, "Invalid protocol version")
        return _reply(request_id, {
            "protocolVersion": requested if requested in SUPPORTED_VERSIONS else LATEST_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "Prism", "version": request.app.version},
        })
    if method == "ping":
        return _reply(request_id, {})
    if method not in {"tools/list", "tools/call"}:
        return _error(request_id, -32601, "Method not found")

    allow_analysis = os.environ.get("PRISM_MCP_ALLOW_ANALYSIS") == "1"
    operation = "tools/list"
    if method == "tools/call":
        name = params.get("name")
        operation = name if isinstance(name, str) and name in allowed_names(allow_analysis) else "unknown_tool"
    denied = await run_in_threadpool(_check_quota, request_id, operation)
    if denied is not None:
        return denied

    if method == "tools/list":
        try:
            tools = await run_in_threadpool(list_tools, allow_analysis=allow_analysis)
            return _reply(request_id, {"tools": tools})
        except Exception:
            return _error(request_id, -32603, "Internal error")

    arguments = params.get("arguments", {})
    if not isinstance(name, str) or not isinstance(arguments, dict):
        return _error(request_id, -32602, "Invalid tool params")
    if operation == "unknown_tool":
        return _error(request_id, -32602, "Unknown tool")
    return await run_in_threadpool(_dispatch, request_id, name, arguments, allow_analysis, version)


def _dispatch(request_id, name, arguments, allow_analysis, version):
    started = time.monotonic()
    outcome = "failed"
    try:
        result = _tool_result(name, arguments, allow_analysis, version)
        response = _reply(request_id, result)
        outcome = "success"
        return response
    except Exception:
        hint = HINTS.get(name, "Check the input schema and access to the selected dataset.")
        if name == "read_chart_aggregates":
            hint = "Supply draft with dataset_id, group_by, measure and aggregation."
        return _reply(request_id, {
            "isError": True,
            "content": [{"type": "text", "text": "The Prism tool could not complete the request. " + hint}],
        })
    finally:
        # Record only a known tool name. Never include arguments, tokens or result data.
        activity.safe_record("mcp", name, outcome, int((time.monotonic() - started) * 1000))
