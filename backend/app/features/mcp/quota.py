"""Reserve MCP capacity atomically in the deployment's metadata store."""

from ... import storage
from ...cluster import db
from ...cluster.context import enabled, identity
from ...infrastructure.persistence.sqlite import ensure_schema
from .settings import WINDOW_SECONDS, quota_limits

SCHEMA = """
CREATE TABLE IF NOT EXISTS prism_mcp_quota (
    workspace TEXT NOT NULL,
    subject TEXT NOT NULL,
    expires_at BIGINT NOT NULL,
    requests INTEGER NOT NULL,
    submissions INTEGER NOT NULL,
    PRIMARY KEY (workspace, subject)
);
"""

# Store one row per identity. An expired row resets on the next admission.
# Both limits share an update so rejected submissions leave the request budget intact.
RESERVE = """
INSERT INTO prism_mcp_quota (workspace, subject, expires_at, requests, submissions)
VALUES (?, ?, ?, 1, ?)
ON CONFLICT (workspace, subject) DO UPDATE SET
    expires_at = excluded.expires_at,
    requests = CASE WHEN prism_mcp_quota.expires_at < excluded.expires_at
                    THEN 1 ELSE prism_mcp_quota.requests + 1 END,
    submissions = CASE WHEN prism_mcp_quota.expires_at < excluded.expires_at
                       THEN excluded.submissions
                       ELSE prism_mcp_quota.submissions + excluded.submissions END
WHERE prism_mcp_quota.expires_at < excluded.expires_at
   OR (prism_mcp_quota.expires_at = excluded.expires_at
       AND prism_mcp_quota.requests < ?
       AND (excluded.submissions = 0 OR prism_mcp_quota.submissions < ?))
RETURNING requests
"""


def migrate(conn):
    conn.execute(SCHEMA)


def _now(conn, clustered):
    if clustered:
        return conn.execute(
            "SELECT floor(extract(epoch FROM clock_timestamp()))::bigint AS seconds"
        ).fetchone()["seconds"]
    return conn.execute("SELECT CAST(strftime('%s', 'now') AS INTEGER)").fetchone()[0]


def reserve(*, submission=False):
    """Return seconds until reset when throttled, or None when admitted."""
    limits = quota_limits()
    who = identity()
    clustered = enabled()
    connect = db.connection if clustered else storage.connect
    statement = RESERVE.replace("?", "%s") if clustered else RESERVE
    with connect() as conn:
        if not clustered:
            ensure_schema(conn, "mcp-quota-v1", SCHEMA)
            conn.execute("BEGIN IMMEDIATE")
        now = _now(conn, clustered)
        expires_at = now - now % WINDOW_SECONDS + WINDOW_SECONDS
        admitted = conn.execute(statement, (
            who.workspace, who.subject, expires_at, int(submission), limits.requests, limits.submissions,
        )).fetchone()
        if admitted is None:
            return max(1, expires_at - _now(conn, clustered))
    return None
