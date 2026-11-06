"""Remove private copies in terminal transport jobs when a run history expires.

Run metadata deletion and this cleanup belong to the same transaction. Analysis
and preparation child jobs remain intact: they back saved datasets and reports.
"""
import json
from fastapi import HTTPException
from ...cluster.context import enabled,identity

TERMINAL={'succeeded','failed','cancelled'}


def redact_run(conn,run_id):
    """Return redacted phase-job count; reject cleanup while a phase can still write."""
    marker={'_agent_run':run_id,'_history_redacted':True}
    result={'history_redacted':True}
    if enabled():
        from psycopg.types.json import Jsonb
        # Lock matching jobs so cancellation/completion cannot race with cleanup.
        rows=conn.execute("SELECT id,status FROM prism_jobs WHERE workspace=%s AND kind='agent_chat' AND payload->>'_agent_run'=%s FOR UPDATE",(identity().workspace,run_id)).fetchall()
        if any(row['status'] not in TERMINAL for row in rows):
            raise HTTPException(409,'Agent phase is still active. Cancel it before deleting history.')
        for row in rows:
            conn.execute('UPDATE prism_jobs SET payload=%s,result=%s,error=NULL WHERE workspace=%s AND id=%s',
                         (Jsonb(marker),Jsonb(result),identity().workspace,row['id']))
        return len(rows)
    rows=conn.execute("SELECT j.id,j.status FROM jobs j JOIN job_dataset_pins p ON p.job_id=j.id WHERE j.kind='agent_chat' AND json_valid(p.pins) AND json_extract(p.pins,'$._agent_run')=?",(run_id,)).fetchall()
    if any(row['status'] not in TERMINAL for row in rows):
        raise HTTPException(409,'Agent phase is still active. Cancel it before deleting history.')
    for row in rows:
        conn.execute('UPDATE jobs SET result=?,error=NULL WHERE id=?',(json.dumps(result),row['id']))
        conn.execute('UPDATE job_dataset_pins SET pins=? WHERE job_id=?',(json.dumps(marker),row['id']))
    return len(rows)
