"""Explicit SQLite ownership and durable, per-catalog schema initialization."""
from contextlib import contextmanager
import hashlib
import sqlite3
from functools import lru_cache
from contextvars import ContextVar
from threading import get_ident
from pathlib import Path

_pool = ContextVar('sqlite_chart_connections', default=None)


@contextmanager
def reuse_connections():
    """Reuse idle handles only within one synchronous operation, never across threads."""
    current = _pool.get()
    if current is not None and not current['closed'] and current['thread'] == get_ident():
        yield
        return
    state = {'thread': get_ident(), 'idle': {}, 'closed': False}
    token = _pool.set(state)
    try:
        yield
    finally:
        _pool.reset(token)
        state['closed'] = True
        for handle in state['idle'].values():
            handle.close()


def _file_key(path):
    path = Path(path).resolve()
    try:
        stat = path.stat()
        return str(path), stat.st_dev, stat.st_ino
    except FileNotFoundError:
        return str(path), None, None


@lru_cache(maxsize=64)
def _fingerprint(script):
    return hashlib.sha256(script.encode()).hexdigest()


@contextmanager
def connection(path):
    """Each lease commits/rolls back; operation-scoped idle handles close at exit."""
    state = _pool.get()
    state = state if state is not None and not state['closed'] and state['thread'] == get_ident() else None
    key = _file_key(path) if state is not None else None
    handle = state['idle'].pop(key, None) if state is not None else None
    if handle is None:
        handle = sqlite3.connect(path, timeout=30)
    healthy = False
    try:
        with handle:
            yield handle
        healthy = True
    finally:
        if healthy and state is not None and not state['closed'] and len(state['idle']) < 8 and _file_key(path) == key:
            handle.row_factory = None
            handle.text_factory = str
            previous = state['idle'].get(key)
            if previous is not None:
                previous.close()
            state['idle'][key] = handle
        else:
            handle.close()


def ensure_schema(handle, name, script, upgrade=None):
    """Apply idempotent DDL only when its fingerprint changes.

    Call before starting a feature transaction. The marker lives in the database,
    so deleting/recreating a catalog or using another process cannot reuse stale
    in-memory initialization state. Failed DDL and its marker roll back together.
    """
    if handle.in_transaction:
        raise RuntimeError('Schema initialization must precede the feature transaction')
    handle.execute('CREATE TABLE IF NOT EXISTS prism_local_schemas (name TEXT PRIMARY KEY, fingerprint TEXT NOT NULL)')
    fingerprint = _fingerprint(script)
    row = handle.execute('SELECT fingerprint FROM prism_local_schemas WHERE name=?', (name,)).fetchone()
    if row and row[0] == fingerprint:
        return
    try:
        handle.executescript('BEGIN IMMEDIATE;\n' + script)
        if upgrade is not None:
            upgrade(handle)
        handle.execute('INSERT INTO prism_local_schemas VALUES (?,?) ON CONFLICT(name) DO UPDATE SET fingerprint=excluded.fingerprint', (name, fingerprint))
        handle.commit()
    except BaseException:
        handle.rollback()
        raise
