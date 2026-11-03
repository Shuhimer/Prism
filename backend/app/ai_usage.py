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
    window=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H')
    with accounts.connection(write=True) as conn:
        row=accounts.execute(conn,'SELECT "window",calls FROM prism_ai_call_budget WHERE workspace=?',(identity().workspace,)).fetchone()
        used=row['calls'] if row and row['window']==window else 0
        if used>=limit: raise HTTPException(429,'AI hourly workspace call budget exhausted.')
        accounts.execute(conn,'''INSERT INTO prism_ai_call_budget VALUES (?,?,?) ON CONFLICT(workspace)
          DO UPDATE SET "window"=excluded."window",calls=excluded.calls''',(identity().workspace,window,used+1))
    return {'window':window,'call':used+1,'limit':limit}
