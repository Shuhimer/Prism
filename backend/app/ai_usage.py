"""Atomic cross-process hourly call admission; failed attempts still consume budget."""
import os
from datetime import datetime, timezone
from fastapi import HTTPException
from . import accounts
from .cluster.context import identity
SCHEMA = '''CREATE TABLE IF NOT EXISTS prism_ai_call_budget (
 workspace TEXT PRIMARY KEY, "window" TEXT NOT NULL, calls INTEGER NOT NULL);'''
def migrate(conn): conn.execute(SCHEMA)

def reserve():
    limit=max(1,int(os.environ.get('PRISM_AI_HOURLY_CALL_LIMIT','100')))
    now = datetime.now(timezone.utc)
    window = now.strftime('%Y-%m-%dT%H')
    with accounts.connection(write=True) as conn:
        row = accounts.execute(conn, """
            INSERT INTO prism_ai_call_budget(workspace, "window", calls) VALUES (?, ?, 1)
            ON CONFLICT(workspace) DO UPDATE SET "window"=excluded."window",
                calls=CASE WHEN prism_ai_call_budget."window"=excluded."window"
                           THEN prism_ai_call_budget.calls+1 ELSE 1 END
            WHERE prism_ai_call_budget."window"<excluded."window"
                OR (prism_ai_call_budget."window"=excluded."window" AND prism_ai_call_budget.calls<?)
            RETURNING calls
        """, (identity().workspace, window, limit)).fetchone()
        if row is None:
            retry_seconds = 3600 - now.minute * 60 - now.second
            raise HTTPException(429, 'AI hourly workspace call budget exhausted.', headers={
                'Retry-After': str(retry_seconds), 'X-Prism-Error-Code': 'ai_hourly_limit',
            })
    return {'window':window,'call':row['calls'],'limit':limit}
