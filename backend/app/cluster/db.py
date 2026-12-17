"""PostgreSQL metadata. Schema initialization is a separate deployment Job."""
import os
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from threading import get_ident
import asyncio
from functools import lru_cache
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


@lru_cache(maxsize=4)
def pool():
    url=os.environ['PRISM_DATABASE_URL']
    return ConnectionPool(url,min_size=0,max_size=int(os.environ.get('PRISM_DB_POOL_SIZE','4')),timeout=10,kwargs={'row_factory':dict_row,'connect_timeout':5,'application_name':'prism'},open=True)


@dataclass
class _ConnectionLease:
    owner: tuple
    conn: object
    active: bool = True


_active_connection=ContextVar('prism_metadata_connection',default=None)


def _connection_owner():
    # Contexts may be copied into worker threads or child asyncio tasks. They
    # must never concurrently borrow a parent's psycopg connection.
    try:task=asyncio.current_task()
    except RuntimeError:task=None
    return get_ident(),task


@contextmanager
def connection():
    owner=_connection_owner()
    active=_active_connection.get()
    if active is not None and active.active and active.owner==owner:
        # psycopg creates a savepoint for nested transactions. In particular,
        # shared-grant locks remain held by the original outer transaction.
        with active.conn.transaction():yield active.conn
        return
    with pool().connection() as conn:
        with conn.transaction():
            lease=_ConnectionLease(owner,conn)
            token=_active_connection.set(lease)
            try:yield conn
            finally:
                # A captured context cannot revive a returned pool connection.
                lease.active=False
                _active_connection.reset(token)


@contextmanager
def dataset_statistics_lock(key):
    """Serialize legacy profile builds across pods without occupying the query pool.

    Waiting on a dedicated session avoids exhausting the pool while the lock owner
    needs connections to read definitions. Session close releases the lock on all exits.
    """
    import psycopg
    with psycopg.connect(os.environ['PRISM_DATABASE_URL'], autocommit=True,
                         connect_timeout=5, application_name='prism-profile-lock') as conn:
        conn.execute("SET lock_timeout='120s'")
        conn.execute('SELECT pg_advisory_lock(hashtextextended(%s,0))', (key,))
        yield


SCHEMA='''
CREATE TABLE IF NOT EXISTS prism_schema(version INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS prism_jobs (
 id TEXT PRIMARY KEY,workspace TEXT NOT NULL,actor TEXT NOT NULL,kind TEXT NOT NULL,payload JSONB NOT NULL,
 request_hash TEXT NOT NULL,idempotency_key TEXT,status TEXT NOT NULL DEFAULT 'queued',attempt INTEGER NOT NULL DEFAULT 0,
 max_attempts INTEGER NOT NULL DEFAULT 3,lease_until TIMESTAMPTZ,available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(),updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),result JSONB,error TEXT,
 request_id TEXT,request_route TEXT,
 UNIQUE(workspace,idempotency_key),CHECK(status IN ('queued','running','succeeded','failed')));
CREATE INDEX IF NOT EXISTS prism_jobs_workspace ON prism_jobs(workspace,created_at DESC);
CREATE INDEX IF NOT EXISTS prism_jobs_leases ON prism_jobs(status,lease_until);
CREATE TABLE IF NOT EXISTS prism_outbox (
 id BIGSERIAL PRIMARY KEY,job_id TEXT NOT NULL REFERENCES prism_jobs(id),queue TEXT NOT NULL,
 delivered_at TIMESTAMPTZ,available_at TIMESTAMPTZ NOT NULL DEFAULT now(),attempts INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS prism_outbox_pending ON prism_outbox(available_at) WHERE delivered_at IS NULL;
CREATE TABLE IF NOT EXISTS prism_datasets (
 workspace TEXT NOT NULL,id TEXT NOT NULL,name TEXT NOT NULL,created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 definition JSONB NOT NULL,profile JSONB,published BOOLEAN NOT NULL DEFAULT FALSE,actor TEXT NOT NULL,
 origin_job TEXT NOT NULL REFERENCES prism_jobs(id),fence INTEGER NOT NULL,PRIMARY KEY(workspace,id));
CREATE INDEX IF NOT EXISTS prism_datasets_workspace ON prism_datasets(workspace,created_at DESC) WHERE published;
CREATE TABLE IF NOT EXISTS prism_dashboards (
 workspace TEXT NOT NULL,id TEXT NOT NULL,name TEXT NOT NULL,widgets JSONB NOT NULL DEFAULT '[]',revision INTEGER NOT NULL DEFAULT 1,
 actor TEXT NOT NULL,updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),PRIMARY KEY(workspace,id));
INSERT INTO prism_schema VALUES (1) ON CONFLICT DO NOTHING;
'''


def migrate_job_trace(conn):
    conn.execute('ALTER TABLE prism_jobs ADD COLUMN IF NOT EXISTS request_id TEXT, ADD COLUMN IF NOT EXISTS request_route TEXT')


def migration_registry():
    """Ordered additive migrations; registration also makes readiness require them."""
    from . import sharing, cache, scheduling, uploads, component_progress
    from .. import models, ai_models, managed_sources, accounts, activity, assets, report_delivery, localization
    # Ordered, transactionally recorded expand migrations. Existing v2 stores
    # upgrade without changing published IDs or queued job payloads.
    from .. import dataset_context,ai_usage,agent_runs,ai_policy
    from ..features.relationships import service as relationships
    from ..features.metrics import service as business_metrics
    from ..features.connections import repository as connections
    from ..features.mcp import quota as mcp_quota
    return (('data-connections-v1', connections.migrate), ('sharing-v2', sharing.migrate), ('query-cache-v1', cache.migrate),
              ('scheduling-v1', scheduling.migrate), ('uploads-v1', uploads.migrate),
              ('managed-sources-v1', managed_sources.migrate), ('models-v1', models.migrate), ('ai-models-v1', ai_models.migrate), ('accounts-v1', accounts.migrate), ('activity-v1', activity.migrate), ('retention-cursors-v1', activity.migrate_retention_cursors), ('assets-v1', assets.migrate), ('report-delivery-v1', report_delivery.migrate), ('localization-v1', localization.migrate), ('dataset-semantics-v1', dataset_context.migrate), ('ai-call-budget-v1', ai_usage.migrate), ('dataset-relationships-v1', relationships.migrate), ('ai-egress-policy-v1', ai_policy.migrate), ('agent-runs-v1', agent_runs.migrate), ('agent-run-counters-v1', agent_runs.migrate_counters), ('agent-browser-leases-v1', agent_runs.migrate_browser_leases), ('workspace-metrics-v1', business_metrics.migrate), ('component-progress-v1', component_progress.migrate),
              ('dispatch-wakeup-v1', scheduling.migrate_dispatch_wakeup), ('mcp-quota-v1', mcp_quota.migrate),
              ('job-trace-v1', migrate_job_trace))


def migrate():
    with connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(74213177)")
        conn.execute(SCHEMA)
        # Expand the v1 status constraint before new workers can publish cancellation.
        if not conn.execute('SELECT version FROM prism_schema WHERE version=2').fetchone():
            conn.execute("ALTER TABLE prism_jobs DROP CONSTRAINT IF EXISTS prism_jobs_status_check")
            conn.execute("ALTER TABLE prism_jobs ADD CONSTRAINT prism_jobs_status_check CHECK(status IN ('queued','running','succeeded','failed','cancelled'))")
            conn.execute('INSERT INTO prism_schema VALUES (2)')
        conn.execute('CREATE TABLE IF NOT EXISTS prism_migrations(name TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())')
        for name, apply in migration_registry():
            if not conn.execute('SELECT name FROM prism_migrations WHERE name=%s', (name,)).fetchone():
                apply(conn)
                conn.execute('INSERT INTO prism_migrations(name) VALUES (%s)', (name,))
        conn.execute('INSERT INTO prism_schema VALUES (3) ON CONFLICT DO NOTHING')


def migration_status():
    """Report missing required migrations without treating future markers as errors."""
    required = [name for name, _ in migration_registry()]
    with connection() as conn:
        tables = conn.execute("SELECT to_regclass('prism_schema') AS schema_table, to_regclass('prism_migrations') AS migrations_table").fetchone()
        version_ready = bool(tables['schema_table']) and conn.execute('SELECT version FROM prism_schema WHERE version=3').fetchone() is not None
        applied = {row['name'] for row in conn.execute('SELECT name FROM prism_migrations')} if tables['migrations_table'] else set()
    missing = [name for name in required if name not in applied]
    return {'ready': version_ready and not missing, 'schema_version_ready': version_ready, 'missing_migrations': missing}


def ready():
    return migration_status()['ready']


if __name__=='__main__':
    migrate();print('PostgreSQL schema is ready.')
