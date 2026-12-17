"""Deployment settings for MCP quota enforcement."""

import os
from dataclasses import dataclass

WINDOW_SECONDS = 60


@dataclass(frozen=True)
class QuotaLimits:
    requests: int
    submissions: int


def quota_limits():
    requests = int(os.environ.get("PRISM_MCP_REQUESTS_PER_MINUTE", "60"))
    submissions = int(os.environ.get("PRISM_MCP_SUBMISSIONS_PER_MINUTE", "5"))
    if not 1 <= submissions < requests <= 2_147_483_647:
        raise ValueError("MCP requires positive quotas with fewer submissions than requests")
    return QuotaLimits(requests, submissions)
