"""Opt-in integer-cursor append-only SQL pilot; immutable materialized outputs.

Remote extraction is incremental. Output merge and profiling still process the
whole snapshot using bounded/spillable execution, not a partition-manifest engine.
"""
import os
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlglot import exp
from ... import connectors, engine, imports, storage
from ..connections.query import execution as query
from ..connections.query.spec import QuerySpec, Parameter, resolve
from .incremental_retention import Retention,apply as apply_retention


class Incremental(BaseModel):
    model_config = ConfigDict(extra='forbid')
    mode: Literal['append_only'] = 'append_only'
    key: str = Field(min_length=1, max_length=512)
    watermark: str = Field(min_length=1, max_length=512)
    overlap: int = Field(default=0, ge=0, le=9223372036854775807)
    full_refresh_every: int = Field(default=24, ge=1, le=10000)
    append_only_confirmed: Literal[True]
    retention: Retention | None = None


class IncrementalError(HTTPException):
    """Safe, actionable contract failures that can be shown in refresh history."""


class SchemaChange(HTTPException):
    def __init__(self, signature):
        super().__init__(409, 'Incremental source schema changed. Restore its schema or register a new dataset.')
        self.signature = signature


def validate(state, entry):
    """Restrict the registered query, never infer arbitrary SQL incrementality."""
    config = Incremental.model_validate(state['incremental'])
    if entry['kind'] not in {'sqlite', 'postgres', 'jdbc'}:
        raise IncrementalError(422, 'Incremental pilot supports SQLite, PostgreSQL and JDBC only.')
    if state.get('parameters'):
        raise IncrementalError(422, 'Incremental pilot does not support SQL parameters or moving filters.')
    sql = state.get('sql') or exp.select('*').from_(exp.to_table(state['table'])).sql(dialect=None if entry['kind']=='jdbc' else entry['kind'])
    spec = QuerySpec(connection=state['connection'], name=state['name'], sql=sql,
                     timezone=state.get('timezone', 'UTC'), timeout_seconds=state['timeout_seconds'])
    _, tree, dialect = query.authorize(spec)
    table = tree.args.get('from') or tree.args.get('from_')
    if (not isinstance(tree, exp.Select) or len(tree.expressions) != 1 or not isinstance(tree.expressions[0], exp.Star)
            or any(tree.expressions[0].args.values()) or not table or not isinstance(table.this, exp.Table)
            or any(v for k, v in table.this.args.items() if k not in {'this', 'db'}) or any(v for k, v in tree.args.items() if k not in {'expressions', 'from', 'from_'})):
        raise IncrementalError(422, 'Incremental pilot requires SELECT * FROM one registered table, without WHERE, JOIN, GROUP BY, LIMIT, aliases or expressions.')
    return config, spec, tree, dialect



def validate_columns(state, entry):
    """Metadata-only registration check; uniqueness/nulls are verified on execution."""
    import pyarrow as pa
    config, spec, tree, dialect = validate(state, entry)
    probe = spec.model_copy(update={'sql': tree.limit(0).sql(dialect=dialect)})
    resolved_entry, probe_tree, dialect = query.authorize(probe)
    try:
        with query.rows(probe, resolved_entry, probe_tree, dialect, {}, True) as (names, fetch, declared):
            for name in (config.key, config.watermark):
                dtype = declared.get(name)
                if name not in names or dtype is None or not pa.types.is_signed_integer(dtype) or dtype.bit_width > 64:
                    raise IncrementalError(422, 'Incremental key and watermark must be declared signed integer columns. Dates, timestamps, text, floats and unknown types are unsupported.')
            if config.retention and config.retention.time_column:
                name=config.retention.time_column;dtype=declared.get(name)
                if name not in names or (dtype is not None and not (pa.types.is_date(dtype) or pa.types.is_timestamp(dtype) or pa.types.is_string(dtype))):
                    raise IncrementalError(422,'Choose a date/time or temporal text column for the retention period.')
    except HTTPException:
        raise
    except Exception as exc:
        raise IncrementalError(422, 'Cannot verify incremental cursor columns. Check source access, declared types and timeout.') from exc

def _integrity(conn, source, key, watermark):
    types = engine.schema(conn, source)
    if types.get(key) not in {'TINYINT', 'SMALLINT', 'INTEGER', 'BIGINT'} or types.get(watermark) not in {'TINYINT', 'SMALLINT', 'INTEGER', 'BIGINT'}:
        raise IncrementalError(422, 'Incremental key and watermark must be signed integer columns; text, dates, timestamps, decimals and floats are unsupported.')
    k, w = engine.ident(key), engine.ident(watermark)
    if conn.execute(f'SELECT 1 FROM ({source}) WHERE {k} IS NULL OR {w} IS NULL LIMIT 1').fetchone():
        raise IncrementalError(422, 'Incremental key and watermark cannot contain nulls.')
    if conn.execute(f'SELECT 1 FROM ({source}) GROUP BY {k} HAVING COUNT(*)>1 LIMIT 1').fetchone():
        raise IncrementalError(422, 'Incremental source key must be unique; duplicate source rows are not silently dropped.')
    return types


def run(state, *, full_reconcile=False):
    entry = connectors.source(state['connection'], connectors.config()[state['connection']]['kind'])
    config, spec, tree, dialect = validate(state, entry)
    previous = state.get('incremental_state') or {}
    cursor = previous.get('cursor')
    old_id = state.get('current_version_id')
    full = bool(full_reconcile or not old_id or not cursor or previous.get('refreshes_since_full', 0) >= config.full_refresh_every)
    lower = None if full else max(-(2**63), int(cursor['watermark']) - config.overlap)
    if lower is not None:
        tree = tree.where(exp.GTE(this=exp.column(config.watermark, quoted=True), expression=exp.Placeholder(this='prism_watermark')))
    tree = tree.order_by(exp.column(config.watermark, quoted=True), exp.column(config.key, quoted=True))
    spec = spec.model_copy(update={'sql': query.render(tree, dialect)[0], 'parameters': {} if lower is None else {
        'prism_watermark': Parameter(type='integer', value=str(lower))}})
    entry, tree, dialect = query.authorize(spec)
    values, executed_at = resolve(spec)
    delta = connectors.temporary('.parquet'); output = connectors.temporary('.parquet')
    try:
        with query.rows(spec, entry, tree, dialect, values, False) as (names, fetch, declared):
            if not names or len(names) != len(set(names)):
                raise IncrementalError(422, 'Give every result column a unique name.')
            count = query.write_parquet(names, fetch, declared, delta, allow_empty=True)
        if not count:
            raise IncrementalError(409, 'Incremental source returned no rows. Append-only validation failed; the previous version and cursor are preserved.')
        import polars as pl
        signature = [(name, str(dtype)) for name, dtype in pl.scan_parquet(delta).collect_schema().items()]
        expected = state['versions'][0]['schema_signature'] if state.get('versions') else None
        if expected is not None and signature != [tuple(v) for v in expected]:
            raise SchemaChange(signature)
        incoming = f'SELECT * FROM read_parquet({engine.literal(delta)})'
        with engine.session(timeout_seconds=state['timeout_seconds']) as conn:
            types = _integrity(conn, incoming, config.key, config.watermark)
            k, w = engine.ident(config.key), engine.ident(config.watermark)
            maximum = conn.execute(f'SELECT {w},{k} FROM ({incoming}) ORDER BY {w} DESC,{k} DESC LIMIT 1').fetchone()
            if cursor and (int(cursor['watermark']),int(cursor['key']))>tuple(map(int,maximum)):
                maximum=(cursor['watermark'],cursor['key'])
            next_cursor = {'watermark': str(maximum[0]), 'key': str(maximum[1])}
            old_rows = 0
            if old_id:
                old = engine._source(old_id)
                old_rows = storage.get(old_id)['rows']
                changed = ' OR '.join(f'd.{engine.ident(name)} IS DISTINCT FROM o.{engine.ident(name)}' for name in types)
                if conn.execute(f'SELECT 1 FROM ({incoming}) d JOIN ({old}) o ON d.{k}=o.{k} WHERE {changed} LIMIT 1').fetchone():
                    raise IncrementalError(409, 'Append-only source changed an existing key. Previous version and cursor are preserved; use a new full-refresh dataset for mutable sources.')
                boundary = 'TRUE' if full else f'o.{w}>={lower}'
                if conn.execute(f'SELECT 1 FROM ({old}) o ANTI JOIN ({incoming}) d ON o.{k}=d.{k} WHERE {boundary} LIMIT 1').fetchone():
                    raise IncrementalError(409, 'Append-only source removed an existing key within the checked range. Previous version and cursor are preserved.')
                fresh = f'SELECT d.* FROM ({incoming}) d ANTI JOIN ({old}) o ON d.{k}=o.{k}'
                added = int(conn.execute(f'SELECT COUNT(*) FROM ({fresh})').fetchone()[0]) if config.retention is None else 0
                merged = incoming if full else f'{old} UNION ALL {fresh}'
            else:
                added = count; merged = incoming
            retained,retention=apply_retention(conn,merged,config,k,w,spec.timezone)
            removed=0
            if config.retention is None:
                total=old_rows+added
            elif old_id:
                # One key comparison computes all counts; do not sort/filter the
                # retained plan independently for total, added and removed rows.
                total,added,removed=map(int,conn.execute(f'SELECT COUNT(d.{k}),COUNT(*) FILTER (WHERE d.{k} IS NOT NULL AND o.{k} IS NULL),COUNT(*) FILTER (WHERE d.{k} IS NULL AND o.{k} IS NOT NULL) FROM ({retained}) d FULL OUTER JOIN ({old}) o ON d.{k}=o.{k}').fetchone())
            else:
                total=int(conn.execute(f'SELECT COUNT(*) FROM ({retained})').fetchone()[0]);added=total
            if total > int(os.environ.get('PRISM_CONNECTOR_MAX_ROWS', '100000000')):
                raise IncrementalError(413, 'Incremental accumulated row limit exceeded.')
            changed=not old_id or bool(added or removed)
            if changed:
                conn.execute(f'COPY ({retained}) TO {engine.literal(output)} (FORMAT PARQUET, COMPRESSION ZSTD)')
                if output.stat().st_size > int(os.environ.get('PRISM_CONNECTOR_MAX_BYTES', str(5*1024**3))):
                    raise IncrementalError(413, 'Incremental snapshot size limit exceeded.')
        # A retention window may legitimately produce an empty, schemaful snapshot.
        result = imports.ingest(state['name'], output, True, allow_empty=bool(config.retention)) if changed else storage.get(old_id)
        state_update = {'cursor': next_cursor, 'refreshes_since_full': 0 if full else previous.get('refreshes_since_full', 0)+1,
                        'last_full_reconcile_at': executed_at if full else previous.get('last_full_reconcile_at')}
        result.update(no_change=not changed, incremental_state=state_update,
                      incremental_refresh={'mode': 'full_reconcile' if full else 'incremental', 'extracted_rows': count,
                                           'added_rows': added, 'removed_rows': removed, 'retention': retention, 'total_rows': total, 'lower_watermark': lower,
                                           'cursor': next_cursor, 'storage_mode': 'materialized_full_snapshot'},
                      sql_execution={'parameters': values, 'executed_at': executed_at, 'timezone': spec.timezone})
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise IncrementalError(422, 'Incremental SQL refresh failed. Check the registered table, integer cursor columns, connection and resource limits.') from exc
    finally:
        delta.unlink(missing_ok=True); output.unlink(missing_ok=True)
