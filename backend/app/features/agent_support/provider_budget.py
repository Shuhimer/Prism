"""Charge every HTTP attempt, including a rejected streaming request."""

from fastapi import HTTPException


def reserve_attempt(reserved_tokens):
    from ... import agent_runs, ai_usage

    agent_runs.reserve(reserved_tokens)
    try:
        return ai_usage.reserve()
    except HTTPException as error:
        if (error.headers or {}).get("X-Prism-Error-Code") == "ai_hourly_limit":
            agent_runs.refund_reservation(reserved_tokens)
        raise
