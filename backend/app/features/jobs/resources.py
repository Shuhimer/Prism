"""Bounded scheduling credits, not an RSS estimate or an OS memory limit.

The weights are deliberately inspectable. They describe operation classes without
scanning data or trusting a client-supplied cost. Native memory still needs an
executor/container limit; historical measurements can calibrate these weights.
"""

import os
from collections import Counter
from threading import Lock
from fastapi import HTTPException

LIGHT = {
    "analysis_candidates",
    "distribution",
    "prepare_preview",
    "connection_test",
    "connector_query_preview",
}
HEAVY = {
    "join",
    "pivot",
    "prepare",
    "upload",
    "import",
    "managed_refresh",
    "connector_query",
    "connector_postgres",
    "connector_s3",
    "connector_sql",
    "connector_object",
    "connector_jdbc",
    "connector_table",
}


def units(kind):
    return (
        1
        if kind in LIGHT
        or kind.startswith("agent_")
        or kind in {"chart", "chart_previews", "query"}
        else 4
        if kind in HEAVY
        else 2
    )


def limit(name, default):
    try:
        value = int(os.environ.get(name, default))
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a positive integer") from exc
    if value < 1:
        raise RuntimeError(f"{name} must be a positive integer")
    return value


class LocalAdmission:
    """Process-wide reservations; the local installation has one API process.

    Reserve capacity separately for short preview work. Per-identity reservations
    bound a caller's share; this is not a preemptive fair CPU scheduler.
    """

    def __init__(self):
        self.lock = Lock()
        self.used = Counter()
        self.owners = Counter()

    def reserve(self, kind, owner):
        lane = "preview" if kind in LIGHT else "batch"
        cost = units(kind)
        budget = limit(
            "PRISM_LOCAL_" + lane.upper() + "_UNITS", 4 if lane == "preview" else 16
        )
        maximum = limit("PRISM_LOCAL_OWNER_MAX_JOBS", 6)
        if cost > budget:
            raise HTTPException(
                422, "This operation exceeds the configured local execution credits."
            )
        with self.lock:
            if self.used[lane] + cost > budget or self.owners[owner, lane] >= maximum:
                raise HTTPException(
                    503,
                    "Execution capacity is reserved. Retry shortly.",
                    headers={
                        "Retry-After": "2",
                        "X-Prism-Error-Code": "queue_capacity",
                    },
                )
            self.used[lane] += cost
            self.owners[owner, lane] += 1
        released = False

        def release():
            nonlocal released
            with self.lock:
                if released:
                    return
                released = True
                self.used[lane] -= cost
                self.owners[owner, lane] -= 1
                if not self.owners[owner, lane]:
                    del self.owners[owner, lane]

        return release

    def snapshot(self):
        with self.lock:
            return {
                "scope": "local_process",
                "cost_basis": "operation_class_credits_not_memory_limit",
                "reserved_units": {
                    lane: self.used[lane] for lane in ("preview", "batch")
                },
                "limits": {
                    "preview_units": limit("PRISM_LOCAL_PREVIEW_UNITS", 4),
                    "batch_units": limit("PRISM_LOCAL_BATCH_UNITS", 16),
                    "owner_jobs_per_lane": limit("PRISM_LOCAL_OWNER_MAX_JOBS", 6),
                },
            }


admission = LocalAdmission()
