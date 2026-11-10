"""Explicit SQLite ownership and durable, per-catalog schema initialization."""
from contextlib import contextmanager
import hashlib
import sqlite3
from functools import lru_cache


@lru_cache(maxsize=64)
def _fingerprint(script):
    return hashlib.sha256(script.encode()).hexdigest()


@contextmanager
def connection(path):
    """Commit/rollback the caller's transaction and always close the handle."""
    handle = sqlite3.connect(path, timeout=30)
    try:
        with handle:
            yield handle
    finally:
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
