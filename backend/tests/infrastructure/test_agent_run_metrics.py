"""Agent operational aggregates must never label or expose per-run payloads."""
from contextlib import contextmanager
from app.cluster import metrics


def test_run_metrics_are_workspace_filtered_and_low_cardinality(monkeypatch):
    queries = []
    class Result:
        def __init__(self, rows): self.rows = rows
        def fetchall(self): return self.rows
        def fetchone(self): return self.rows[0]
    class Connection:
        def execute(self, sql, params):
            queries.append((sql, params))
            if 'FROM prism_agent_runs' in sql:
                return Result([{'state':'running','n':2,'calls':7,'tokens':3500,'phase':3,'age':30},
                               {'state':'waiting_user','n':1,'calls':2,'tokens':1000,'phase':1,'age':900}])
            if 'GROUP BY status' in sql:return Result([{'status':'queued','n':1}])
            if 'prism_outbox' in sql:return Result([{'n':0,'age':0}])
            if ' AS age ' in sql:return Result([{'age':2}])
            return Result([{'n':0}])
    @contextmanager
    def connection():yield Connection()
    monkeypatch.setattr(metrics.db,'connection',connection)
    value = metrics.snapshot('private-workspace')
    assert all(params == ('private-workspace','private-workspace') for _,params in queries)
    assert value['agent_runs'] == {'running':2,'waiting_user':1}
    assert value['agent_retained_calls'] == 9
    assert value['agent_retained_reserved_tokens'] == 4500
    assert value['agent_max_phase'] == 3
    # User decision wait must not look like a stuck running task.
    assert value['agent_oldest_active_update_seconds'] == 30
    exported = metrics.prometheus(value)
    assert 'prism_agent_runs{status="waiting_user"} 1' in exported
    assert 'private-workspace' not in exported
    assert 'request' not in exported and 'owner' not in exported


def test_unknown_run_states_collapse_to_one_safe_label():
    value = {'jobs':{},'agent_runs':{'future-state':2,'private\"\nmalformed':1,'completed':4},'alerts':[]}
    output = metrics.prometheus(value)
    assert 'prism_agent_runs{status="other"} 3' in output
    assert 'prism_agent_runs{status="completed"} 4' in output
    assert 'future-state' not in output and 'malformed' not in output
