"""Replica-aware scheduler progress, separate from dispatcher liveness."""
import os
from uuid import uuid4
from . import db
INSTANCE=uuid4().hex
SCHEMA='''CREATE TABLE IF NOT EXISTS prism_component_progress (
 component TEXT NOT NULL,instance TEXT NOT NULL,attempted_at TIMESTAMPTZ NOT NULL,
 succeeded_at TIMESTAMPTZ,status TEXT NOT NULL,PRIMARY KEY(component,instance));'''


def migrate(conn):conn.execute(SCHEMA)


def mark(status):
    with db.connection() as conn:
        conn.execute("DELETE FROM prism_component_progress WHERE attempted_at<now()-interval '1 day'")
        conn.execute('''INSERT INTO prism_component_progress VALUES ('source_scheduler',%s,now(),
          CASE WHEN %s='succeeded' THEN now() END,%s) ON CONFLICT(component,instance) DO UPDATE SET
          attempted_at=CASE WHEN excluded.status='running' THEN now() ELSE prism_component_progress.attempted_at END,
          succeeded_at=CASE WHEN excluded.status='succeeded' THEN now() ELSE prism_component_progress.succeeded_at END,
          status=excluded.status''',(INSTANCE,status,status))


def snapshot(conn):
    threshold=max(5,float(os.environ.get('PRISM_ALERT_SOURCE_SCHEDULER_SECONDS','60')))
    row=conn.execute('''SELECT min(extract(epoch FROM now()-succeeded_at)) AS age,
        count(*) FILTER(WHERE status='running' AND attempted_at<now()-(%s*interval '1 second')) AS stalled
        FROM prism_component_progress WHERE component='source_scheduler' ''',(threshold,)).fetchone()
    age=None if row['age'] is None else max(0,float(row['age']))
    return {'source_scheduler_success_age_seconds':age,
            'source_scheduler_stale':int(age is None or age>threshold),
            'source_scheduler_stalled_replicas':int(row['stalled'])}
