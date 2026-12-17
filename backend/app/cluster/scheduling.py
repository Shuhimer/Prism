"""Per-workspace execution limits and fair, bounded broker dispatch reservations."""
import os
from ..features.jobs.resources import units, limit as configured_limit

INTERACTIVE = {'chart','chart_previews','query'}


def lane(kind): return 'interactive' if kind in INTERACTIVE else 'batch'
def capacity(kind):
    return max(1,int(os.environ.get('PRISM_WORKSPACE_RUNNING_'+lane(kind).upper(),'1')))


def resource_capacity(kind):
    return configured_limit('PRISM_WORKSPACE_'+lane(kind).upper()+'_UNITS',8)


def migrate(conn):
    conn.execute('''
    CREATE TABLE IF NOT EXISTS prism_dispatch_reservations (
      job_id TEXT PRIMARY KEY REFERENCES prism_jobs(id) ON DELETE CASCADE,
      workspace TEXT NOT NULL,lane TEXT NOT NULL,expires_at TIMESTAMPTZ NOT NULL);
    CREATE INDEX IF NOT EXISTS prism_dispatch_reservations_tenant ON prism_dispatch_reservations(workspace,lane,expires_at);
    CREATE TABLE IF NOT EXISTS prism_workspace_schedule (
      workspace TEXT NOT NULL,lane TEXT NOT NULL,last_dispatch TIMESTAMPTZ NOT NULL DEFAULT now(),PRIMARY KEY(workspace,lane));
    ''')


def migrate_dispatch_wakeup(conn):
    # Send an anonymous hint at commit. Multiple writes in one transaction
    # coalesce, and consumers still read eligibility from the durable tables.
    conn.execute("""
    CREATE FUNCTION prism_notify_dispatch() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      PERFORM pg_notify('prism_dispatch', '');
      RETURN NULL;
    END;
    $$;
    CREATE TRIGGER prism_outbox_wake_dispatch AFTER INSERT ON prism_outbox
      FOR EACH ROW WHEN (NEW.delivered_at IS NULL AND NEW.available_at <= now())
      EXECUTE FUNCTION prism_notify_dispatch();
    CREATE TRIGGER prism_job_wake_dispatch AFTER UPDATE OF status ON prism_jobs
      FOR EACH ROW WHEN ((OLD.status='running' AND NEW.status<>'running') OR
                        (OLD.status='queued' AND NEW.status='cancelled'))
      EXECUTE FUNCTION prism_notify_dispatch();
    """)


def release(conn,identifier,*,expires_at=None):
    if expires_at is not None:
        conn.execute('DELETE FROM prism_dispatch_reservations WHERE job_id=%s AND expires_at=%s',(identifier,expires_at))
    else:
        conn.execute('DELETE FROM prism_dispatch_reservations WHERE job_id=%s',(identifier,))


def claim(conn,identifier,lease):
    reference=conn.execute('SELECT workspace FROM prism_jobs WHERE id=%s',(identifier,)).fetchone()
    if not reference: return None
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",('prism-run:'+reference['workspace'],))
    row=conn.execute('SELECT *,available_at<=now() AS ready,lease_until<now() AS expired FROM prism_jobs WHERE id=%s FOR UPDATE',(identifier,)).fetchone()
    if not row or row['status'] not in {'queued','running'}:
        release(conn,identifier);return None
    if not row['ready'] or row['attempt']>=row['max_attempts'] or (row['status']=='running' and not row['expired']): return None
    running=conn.execute("SELECT kind,actor,count(*) AS n FROM prism_jobs WHERE workspace=%s AND id<>%s AND status='running' AND lease_until>now() GROUP BY kind,actor",(row['workspace'],identifier)).fetchall()
    used=sum(item['n'] for item in running if lane(item['kind'])==lane(row['kind']))
    spent=sum(item['n']*units(item['kind']) for item in running if lane(item['kind'])==lane(row['kind']))
    owned=sum(item['n'] for item in running if item['actor']==row['actor'] and lane(item['kind'])==lane(row['kind']))
    if used>=capacity(row['kind']) or spent+units(row['kind'])>resource_capacity(row['kind']) or owned>=configured_limit('PRISM_ACTOR_RUNNING_PER_LANE',2):
        # Ack this duplicate/deferred broker delivery, but retain a durable retry.
        # Attempt increments only when actual execution starts.
        conn.execute("UPDATE prism_jobs SET status='queued',lease_until=NULL,available_at=now()+interval '1 second',updated_at=now() WHERE id=%s",(identifier,))
        release(conn,identifier)
        # A publisher can still be recording the outcome of the delivery that
        # reached this worker. Give the retry a new outbox ID so its acknowledgement
        # cannot consume the retry. Preserve any pending broker backoff.
        conn.execute('''WITH retired AS (
            UPDATE prism_outbox SET delivered_at=now()
            WHERE job_id=%s AND delivered_at IS NULL RETURNING available_at
          )
          INSERT INTO prism_outbox(job_id,queue,available_at)
          SELECT id,%s,GREATEST(available_at,(SELECT max(available_at) FROM retired))
          FROM prism_jobs WHERE id=%s''',(identifier,'prism.'+lane(row['kind']),identifier))
        return None
    result=conn.execute("UPDATE prism_jobs SET status='running',error=NULL,attempt=attempt+1,lease_until=now()+(%s*interval '1 second'),updated_at=now() WHERE id=%s RETURNING *",(lease,identifier)).fetchone()
    release(conn,identifier)
    return result


def dispatch_rows(conn,limit=20):
    # Serialize reservation allocation, never the broker's actual execution.
    conn.execute('SELECT pg_advisory_xact_lock(74213179)')
    conn.execute('DELETE FROM prism_dispatch_reservations WHERE expires_at<=now()')
    conn.execute("UPDATE prism_outbox o SET delivered_at=now() FROM prism_jobs j WHERE o.job_id=j.id AND o.delivered_at IS NULL AND j.status IN ('succeeded','failed','cancelled')")
    candidate_sql='''
      WITH pending AS (
        SELECT o.id AS outbox_id,j.workspace,j.actor,j.kind,j.id AS job_id,o.queue,j.created_at,
          j.request_id,j.request_route,j.attempt,
          CASE WHEN j.kind IN ('chart','chart_previews','query') THEN 'interactive' ELSE 'batch' END AS lane,
          row_number() OVER (PARTITION BY j.workspace,o.queue,j.actor,j.kind ORDER BY o.id) AS rank
        FROM prism_outbox o JOIN prism_jobs j ON j.id=o.job_id
        WHERE o.delivered_at IS NULL AND o.available_at<=now() AND j.available_at<=now()
          AND j.status='queued' AND NOT EXISTS
            (SELECT 1 FROM prism_dispatch_reservations r WHERE r.job_id=j.id))
      SELECT p.* FROM pending p LEFT JOIN prism_workspace_schedule s ON s.workspace=p.workspace AND s.lane=p.lane
      WHERE p.rank=1 ORDER BY s.last_dispatch NULLS FIRST,p.created_at,p.outbox_id LIMIT %s OFFSET %s
    '''
    cursor=conn.cursor(name='prism_dispatch_candidates')
    cursor.execute(candidate_sql.replace(' LIMIT %s OFFSET %s',''))
    def pages():
        while True:
            batch=cursor.fetchmany(1000)
            if not batch:return
            yield from batch
    rows=[]
    full_lanes=set()
    try:
        for candidate in pages():
            if len(rows)>=limit: break
            if units(candidate['kind'])>resource_capacity(candidate['kind']):
                conn.execute("UPDATE prism_jobs SET error=%s WHERE id=%s AND status='queued'",('Configured execution credits are below this operation cost. Increase the lane budget or cancel this job.',candidate['job_id']))
                continue
            workspace_lane=(candidate['workspace'],candidate['lane'])
            if workspace_lane in full_lanes: continue
            held=conn.execute('''SELECT kind,actor,count(*) AS n FROM prism_jobs j WHERE workspace=%s AND
              (CASE WHEN kind IN ('chart','chart_previews','query') THEN 'interactive' ELSE 'batch' END)=%s AND
              ((status='running' AND lease_until>now()) OR (status='queued' AND EXISTS
                (SELECT 1 FROM prism_dispatch_reservations r WHERE r.job_id=j.id AND r.expires_at>now()))) GROUP BY kind,actor''',workspace_lane).fetchall()
            if sum(row['n'] for row in held)>=capacity(candidate['kind']):
                # Revisit earlier candidates on the next scan if a slot opens
                # concurrently. Later candidates in this lane would overtake them.
                full_lanes.add(workspace_lane)
                continue
            if sum(row['n']*units(row['kind']) for row in held)+units(candidate['kind'])>resource_capacity(candidate['kind']): continue
            if sum(row['n'] for row in held if row['actor']==candidate['actor'])>=configured_limit('PRISM_ACTOR_RUNNING_PER_LANE',2): continue
            reservation=conn.execute("""INSERT INTO prism_dispatch_reservations(job_id,workspace,lane,expires_at)
                VALUES (%s,%s,%s,clock_timestamp()+interval '30 seconds')
                ON CONFLICT DO NOTHING RETURNING expires_at""",(candidate['job_id'],candidate['workspace'],candidate['lane'])).fetchone()
            if not reservation: continue
            conn.execute('''INSERT INTO prism_workspace_schedule(workspace,lane) VALUES (%s,%s)
                ON CONFLICT(workspace,lane) DO UPDATE SET last_dispatch=now()''',(candidate['workspace'],candidate['lane']))
            rows.append({**candidate,'reservation_expiry':reservation['expires_at']})
    finally:cursor.close()
    return rows
