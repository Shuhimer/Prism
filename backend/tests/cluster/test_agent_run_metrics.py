"""Real PostgreSQL workspace isolation for retained agent operational aggregates."""
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from app.cluster import db


def test_agent_run_metrics_are_scoped_by_workspace(cluster):
    workspace='agent-metrics-'+uuid4().hex
    other='other-'+workspace
    stamp=datetime.now(timezone.utc)-timedelta(seconds=45)
    with db.connection() as conn:
        for space,state,calls,tokens,phase in [(workspace,'paused',3,100,2),(other,'paused',50,9000,20)]:
            conn.execute('INSERT INTO prism_agent_runs VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                         (uuid4().hex,space,'user','{}','{}',state,phase,None,1,calls,tokens,None,stamp.isoformat(),stamp.isoformat()))
    try:
        with cluster['client'](workspace) as client:
            response=client.get('/api/operations')
            assert response.status_code==200,response.text
            data=response.json()
            assert data['agent_runs']=={'paused':1}
            assert data['agent_retained_calls']==3
            assert data['agent_retained_reserved_tokens']==100
            assert data['agent_max_phase']==2
            assert data['agent_oldest_active_update_seconds']==0
            assert other not in response.text
    finally:
        with db.connection() as conn:
            conn.execute('DELETE FROM prism_agent_runs WHERE workspace IN (%s,%s)',(workspace,other))
