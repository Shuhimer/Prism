"""Small, tenant-scoped query results and single-flight references in PostgreSQL.

Only immutable dataset queries participate. A coalesced running job cannot be
cancelled by a single subscriber; callers can abandon their own HTTP polling.
"""
import hashlib
import json
import os
from .context import identity

VERSION = 'query-result-v2'


def migrate(conn):
    conn.execute('''
    CREATE TABLE IF NOT EXISTS prism_query_cache (
      workspace TEXT NOT NULL,fingerprint TEXT NOT NULL,job_id TEXT NOT NULL REFERENCES prism_jobs(id) ON DELETE CASCADE,
      shared BOOLEAN NOT NULL DEFAULT FALSE,expires_at TIMESTAMPTZ,last_used TIMESTAMPTZ NOT NULL DEFAULT now(),
      PRIMARY KEY(workspace,fingerprint));
    CREATE INDEX IF NOT EXISTS prism_query_cache_job ON prism_query_cache(job_id);
    CREATE INDEX IF NOT EXISTS prism_query_cache_expiry ON prism_query_cache(expires_at);
    CREATE TABLE IF NOT EXISTS prism_request_keys (
      workspace TEXT NOT NULL,key TEXT NOT NULL,request_hash TEXT NOT NULL,
      job_id TEXT NOT NULL REFERENCES prism_jobs(id) ON DELETE CASCADE,PRIMARY KEY(workspace,key));
    ''')


def canonical_filters(filters):
    """AND conditions and OR values are commutative; null stays typed."""
    normalized=[]
    for condition in filters:
        item=dict(condition)
        if item.get('operator')=='in':
            item['values']=sorted(set(item.get('values',[])),key=lambda value:json.dumps(value,ensure_ascii=False))
        normalized.append(item)
    return sorted(normalized,key=lambda item:json.dumps(item,sort_keys=True,ensure_ascii=False))


def fingerprint(conn,kind,payload):
    if payload.get('spec',{}).get('related_filters'): return None
    if kind not in {'chart','query'} or int(os.environ.get('PRISM_QUERY_CACHE_SECONDS','60'))<=0:
        return None
    from ..charts import ChartRequest
    from ..query_models import TableQuery
    if kind=='chart':
        chart=ChartRequest(**payload['spec'])
        spec=chart.model_dump(exclude={'preview_only'} if chart.include_selections else None)
        spec.pop('title',None);spec.pop('color',None)
        if not chart.prompt_evidence:spec.pop('prompt_evidence',None)
        spec['cross_filters']=canonical_filters(spec['cross_filters'])
    else:
        spec=TableQuery(**payload['spec']).model_dump()
        spec['filters']=canonical_filters(spec['filters'])
    row=conn.execute('SELECT definition FROM prism_datasets WHERE workspace=%s AND id=%s AND published',(identity().workspace,payload.get('_dataset_pins',{}).get(payload['identifier'],payload['identifier']))).fetchone()
    if not row:
        # Validation stays in the route/worker for unsupported internal requests.
        return None
    logical=[VERSION,os.environ.get('PRISM_RESULT_CACHE_VERSION','1'),os.environ.get('DATA_VIZ_EXECUTION_ENGINE','polars'),identity().workspace,kind,payload['identifier'],row['definition'],payload.get('_dataset_pins',{}),spec,payload.get('shared_scope')]
    return hashlib.sha256(json.dumps(logical,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def reuse(conn,key):
    if not key: return None
    entry=conn.execute('SELECT job_id FROM prism_query_cache WHERE workspace=%s AND fingerprint=%s',(identity().workspace,key)).fetchone()
    if not entry: return None
    row=conn.execute('SELECT * FROM prism_jobs WHERE id=%s FOR UPDATE',(entry['job_id'],)).fetchone()
    # Read expiry after obtaining the job lock: a concurrent finish may have
    # changed running -> succeeded while this transaction was waiting for it.
    current=conn.execute('SELECT expires_at>now() AS fresh FROM prism_query_cache WHERE workspace=%s AND fingerprint=%s AND job_id=%s',(identity().workspace,key,entry['job_id'])).fetchone()
    if current and row and (row['status'] in {'queued','running'} or (row['status']=='succeeded' and current['fresh'])):
        # The job lock serializes this with cancel/finish. Protect even same-actor
        # requests: two tabs have independent lifetimes and share this execution.
        conn.execute('UPDATE prism_query_cache SET shared=TRUE,last_used=now() WHERE workspace=%s AND fingerprint=%s',(identity().workspace,key))
        return row
    return None


def remember_request(conn,key,digest,job_id):
    if key:
        conn.execute('INSERT INTO prism_request_keys(workspace,key,request_hash,job_id) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING',(identity().workspace,key,digest,job_id))


def request(conn,key):
    if not key: return None
    return conn.execute('SELECT j.*,k.request_hash AS alias_hash FROM prism_request_keys k JOIN prism_jobs j ON j.id=k.job_id WHERE k.workspace=%s AND k.key=%s FOR UPDATE OF j',(identity().workspace,key)).fetchone()


def protect(conn,job_id):
    conn.execute('UPDATE prism_query_cache SET shared=TRUE,last_used=now() WHERE job_id=%s',(job_id,))


def register(conn,key,job_id):
    if key:
        conn.execute('''INSERT INTO prism_query_cache(workspace,fingerprint,job_id) VALUES (%s,%s,%s)
            ON CONFLICT(workspace,fingerprint) DO UPDATE SET job_id=excluded.job_id,shared=FALSE,expires_at=NULL,last_used=now()''',(identity().workspace,key,job_id))


def protected(conn,job_id):
    return conn.execute('SELECT 1 FROM prism_query_cache WHERE job_id=%s AND shared',(job_id,)).fetchone() is not None


def complete(conn,job_id,result=None,failed=False):
    if not conn.execute('SELECT 1 FROM prism_query_cache WHERE job_id=%s',(job_id,)).fetchone(): return
    maximum=int(os.environ.get('PRISM_QUERY_CACHE_RESULT_BYTES',str(1024**2)))
    size=len(json.dumps(result,allow_nan=False).encode()) if result is not None else 0
    if failed or result is None or size>maximum:
        conn.execute('DELETE FROM prism_query_cache WHERE job_id=%s',(job_id,))
        return
    conn.execute('SELECT pg_advisory_xact_lock(74213180)')
    conn.execute("UPDATE prism_query_cache SET expires_at=now()+(%s*interval '1 second'),last_used=now() WHERE job_id=%s",(int(os.environ.get('PRISM_QUERY_CACHE_SECONDS','60')),job_id))
    # Eviction removes references only. Durable job history remains available.
    conn.execute('DELETE FROM prism_query_cache WHERE expires_at<now()')
    conn.execute('''DELETE FROM prism_query_cache WHERE (workspace,fingerprint) IN (
        SELECT workspace,fingerprint FROM prism_query_cache WHERE workspace=%s AND expires_at IS NOT NULL
        ORDER BY last_used DESC OFFSET %s)''',(identity().workspace,max(0,int(os.environ.get('PRISM_QUERY_CACHE_WORKSPACE_ENTRIES','128')))))
    conn.execute('''DELETE FROM prism_query_cache WHERE (workspace,fingerprint) IN (
        SELECT workspace,fingerprint FROM prism_query_cache WHERE expires_at IS NOT NULL
        ORDER BY last_used DESC OFFSET %s)''',(max(0,int(os.environ.get('PRISM_QUERY_CACHE_MAX_ENTRIES','4096'))),))
