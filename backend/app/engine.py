"""Bounded DuckDB sessions over immutable Parquet and declarative views."""
import logging
import math
import os
import re
import shutil
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import duckdb
from fastapi import HTTPException

from .query_runtime import SLOTS as SLOTS
from .query_runtime import clean, query_slot


# A viewport budget bounds responses, not the width of accepted source tables.
PROFILE_BATCH_COLUMNS = 32
WIDE_PROFILE_COLUMNS = 1024
FIXED_PROFILE_BATCH_CELLS = 128 * 1024
PREVIEW_COLUMNS = 100
PREVIEW_CELLS = 10_000


def preview_window(names):
    names = list(names)
    selected = names[:PREVIEW_COLUMNS]
    limit = min(100, max(1, PREVIEW_CELLS // max(1, len(selected))))
    return selected, limit, {
        'preview_columns': selected, 'total_columns': len(names),
        'preview_column_offset': 0, 'preview_column_limit': len(selected),
        'preview_truncated_columns': len(selected) < len(names),
    }


def query_window(columns, spec):
    names = list(columns)
    if spec.columns:
        selected = list(spec.columns)
        if len(set(selected)) != len(selected) or any(name not in columns for name in selected):
            raise HTTPException(422, '조회할 열을 확인해 주세요.')
        offset = 0
        more = False
    else:
        offset = spec.column_offset
        selected = names[offset:offset + spec.column_limit]
        more = offset + len(selected) < len(names)
    if len(selected) > PREVIEW_CELLS:
        raise HTTPException(422, '한 화면의 셀 예산을 초과했습니다. 조회할 열을 나눠 요청해 주세요.')
    limit = min(spec.limit, max(1, PREVIEW_CELLS // max(1, len(selected))))
    return selected, limit, {'total_columns':len(names), 'column_offset':offset,
        'column_limit':len(selected), 'has_more_columns':more,
        'requested_limit':spec.limit, 'cell_budget':PREVIEW_CELLS}


def ident(value: str) -> str:
    if not value or '\x00' in value:
        raise HTTPException(422, '유효한 열 이름이 필요합니다.')
    return '"' + value.replace('"', '""') + '"'


def literal(value) -> str:
    if value is None: return 'NULL'
    if isinstance(value, bool): return 'TRUE' if value else 'FALSE'
    if isinstance(value, (int, float)):
        if not math.isfinite(value): raise HTTPException(422, '유한한 수치가 필요합니다.')
        return repr(value)
    text = str(value)
    if '\x00' in text: raise HTTPException(422, 'NUL 문자는 사용할 수 없습니다.')
    return "'" + text.replace("'", "''") + "'"


def numeric(dtype: str) -> bool:
    value=dtype.strip().upper()
    if '[' in value or ']' in value:return False
    return bool(re.match(r'^(?:U?INT(?:8|16|32|64|128)?|REAL|NUMBER|NUMERIC)(?:$|\(|\[)',value)) or any(value.startswith(prefix) for prefix in ['TINYINT','SMALLINT','INTEGER','BIGINT','HUGEINT','UTINYINT','USMALLINT','UINTEGER','UBIGINT','UHUGEINT','FLOAT','DOUBLE','DECIMAL'])


def temporal(dtype: str) -> bool:
    value=dtype.strip().upper()
    return '[' not in value and ']' not in value and (value == 'DATE' or value.startswith('TIMESTAMP'))


def coordinate(column: str, dtype: str) -> str:
    # Epoch milliseconds are shared by both engines, ECharts and range filters.
    return f'epoch({ident(column)}) * 1000.0' if temporal(dtype) else finite(column)


def finite(column: str) -> str:
    return f'CASE WHEN isfinite(TRY_CAST({ident(column)} AS DOUBLE)) THEN TRY_CAST({ident(column)} AS DOUBLE) END'


def category(column: str) -> str:
    return f"CAST({ident(column)} AS VARCHAR)"


def cross_filter_operands(filters, columns, *, invalid_range):
    """Validate each column and separate null membership from literal labels."""
    for condition in filters:
        column = condition.column
        if column not in columns:
            raise HTTPException(422, f'필터 열이 없습니다: {column}')
        dtype = columns[column]
        if condition.operator == 'in':
            values = [value for value in condition.values if value is not None]
            yield condition, dtype, (values, None in condition.values)
        else:
            if not (numeric(dtype) or temporal(dtype)):
                raise HTTPException(422, invalid_range)
            yield condition, dtype, None


def where(filters, columns) -> str:
    if not isinstance(columns, dict):
        columns = dict.fromkeys(columns, 'DOUBLE')
    clauses = []
    for condition, dtype, membership in cross_filter_operands(
        filters, columns, invalid_range='범위 필터는 수치형 또는 날짜·시간 열에 적용할 수 있습니다.',
    ):
        if membership is not None:
            values, match_null = membership
            label = category(condition.column)
            terms = [f'{label} IN ({",".join(literal(v) for v in values)})'] if values else []
            if match_null: terms.append(f'{ident(condition.column)} IS NULL')
            clauses.append('(' + ' OR '.join(terms) + ')')
        else:
            col = coordinate(condition.column, dtype)
            clauses.append(f'isfinite(TRY_CAST({col} AS DOUBLE))')
            if condition.lower is not None: clauses.append(f'{col} >= {literal(condition.lower)}')
            if condition.upper is not None: clauses.append(f'{col} {"<=" if condition.upper_inclusive else "<"} {literal(condition.upper)}')
    return ' AND '.join(clauses) or 'TRUE'


@contextmanager
def session(timeout_seconds=None):
    deadline = time.monotonic() + timeout_seconds if timeout_seconds is not None else None
    with query_slot('쿼리 실행 대기열이 가득 찼습니다. 잠시 후 다시 시도해 주세요.', timeout_seconds=timeout_seconds):
        with _duckdb_session(deadline) as connection:
            yield connection


@contextmanager
def _duckdb_session(deadline):
    from . import storage
    connection = None
    timer = None
    folder = None
    timeout_detail = '쿼리 제한 시간을 초과했습니다. 필터 또는 집계 범위를 줄여 주세요.'
    try:
        root = storage.catalog_path().parent / 'query-tmp'
        root.mkdir(parents=True, exist_ok=True)
        folder = tempfile.mkdtemp(prefix='query-', dir=root)
        memory = os.environ.get('DATA_VIZ_QUERY_MEMORY', '256MB')
        if not re.fullmatch(r'[1-9]\d*(MB|GB)', memory): raise HTTPException(500, '쿼리 메모리 설정이 잘못되었습니다.')
        connection = duckdb.connect(config={'memory_limit':memory,'threads':max(1,min(4,int(os.environ.get('DATA_VIZ_QUERY_THREADS','2')))),'temp_directory':folder,'preserve_insertion_order':False})
        from .cluster.ranged import filesystem
        remote=filesystem()
        if remote is not None:connection.register_filesystem(remote)
        connection.execute("SET max_temp_directory_size='8GiB'")
        connection.execute('SET enable_progress_bar=false')

        started = time.monotonic()
        query_deadline = started + float(os.environ.get('DATA_VIZ_QUERY_TIMEOUT', '120'))
        if deadline is not None:
            query_deadline = min(query_deadline, deadline)
        duration = query_deadline - started
        if duration <= 0:
            raise HTTPException(408, timeout_detail)
        timer = threading.Timer(duration, connection.interrupt)
        timer.daemon = True
        timer.start()
        yield connection
    except duckdb.InterruptException as exc:
        raise HTTPException(408, timeout_detail) from exc
    except duckdb.OutOfMemoryException as exc:
        raise HTTPException(507, '설정한 쿼리 메모리·임시 디스크 한도를 초과했습니다.') from exc
    except duckdb.Error as exc:
        raise HTTPException(422, '데이터 쿼리를 실행할 수 없습니다. 열의 자료형과 입력 형식을 확인해 주세요.') from exc
    finally:
        if timer is not None and timer.ident is not None:
            # Let an interrupt already in progress finish before closing the connection.
            timer.cancel()
            timer.join()
        try:
            if connection is not None:
                connection.close()
        finally:
            if folder is not None:
                shutil.rmtree(folder, onexc=lambda function, path, exc: logging.getLogger(__name__).warning('Could not remove query temp entry %s: %s', path, exc))


def rows(connection, sql: str, *, exact_decimals=False):
    cursor = connection.execute(sql)
    columns = [item[0] for item in cursor.description]
    return [clean(dict(zip(columns, record)), exact_decimals=exact_decimals) for record in cursor.fetchall()]


def schema(connection, source: str):
    return {row[0]:row[1] for row in connection.execute(f'DESCRIBE SELECT * FROM ({source})').fetchall()}


def source(identifier,seen=None,*,as_relation=False):
    """Build an authorized statement or a relation suitable for a projected FROM."""
    value=_source(identifier,seen,as_relation=as_relation)
    if seen is not None:return value
    from .features.relationships.execution import sql
    if not as_relation:return sql(identifier,value)
    statement=f'SELECT * FROM {value}'
    scoped=sql(identifier,statement)
    return value if scoped==statement else f'({scoped})'


def source_ancestors(identifier, seen, message):
    """Never mutate a sibling join's ancestry when traversing a dataset DAG."""
    if seen is None:
        seen = set()
    if identifier in seen or len(seen) >= 12:
        raise HTTPException(422, message)
    return set(seen) | {identifier}


def local_parquet_path(definition, missing):
    from . import storage
    root = storage.catalog_path().parent.resolve()
    path = (root / definition["path"]).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise HTTPException(404, missing)
    return path


def _source(identifier: str, seen=None, *, as_relation=False) -> str:
    from . import storage
    seen = source_ancestors(identifier, seen, '순환 참조 또는 너무 깊은 데이터 연결입니다.')
    definition = storage.definition(identifier)
    kind = definition['kind']
    if kind == 'file':
        if 'object' in definition:
            from .cluster.ranged import url
            relation = f'read_parquet({literal(url(definition["object"]))})'
        elif 'external_files' in definition:
            from .imports import checked_paths
            files=checked_paths(definition)
            relation = f'read_parquet([{",".join(literal(path) for path in files)}],hive_partitioning={str(definition.get("hive_partitioning",False)).lower()},union_by_name=true)'
        else:
            path = local_parquet_path(definition, '데이터 파일이 없습니다.')
            relation = f'read_parquet({literal(path)})'
        return relation if as_relation else f'SELECT * FROM {relation}'
    if kind == 'join':
        left = source(definition['left_id'], seen)
        right = source(definition['right_id'], seen)
        select = [f'l.{ident(name)} AS {ident(name)}' for name in definition['left_columns']]
        select += [f'r.{ident(original)} AS {ident(alias)}' for original,alias in definition['right_columns'].items()]
        on = ' AND '.join(f'l.{ident(key["left"])} = r.{ident(key["right"])}' for key in definition['keys'])
        if definition.get('null_join_key'): on='FALSE'
        how = {'inner':'INNER','left':'LEFT','right':'RIGHT','full':'FULL'}[definition['how']]
        statement = f'SELECT {",".join(select)} FROM ({left}) l {how} JOIN ({right}) r ON {on}'
        return f'({statement})' if as_relation else statement
    if kind == 'pivot':
        parent = source(definition['source_id'], seen)
        columns = definition['source_columns']
        from .query_models import CrossFilter
        conditions = [CrossFilter(**item) for item in definition['filters']]
        clause = where(conditions, columns)
        keys = [ident(col) for col in definition['rows']]
        measure = finite(definition['value']) if numeric(columns[definition['value']]) else ident(definition['value'])
        aggregate = {'sum':'sum','mean':'avg','count':'count','median':'median','min':'min','max':'max'}[definition['aggregation']]
        measures = [f'{aggregate}(CASE WHEN CAST({ident(definition["column"])} AS VARCHAR)={literal(value)} THEN {measure} END) AS {ident(value)}' for value in definition['values']]
        statement = f'SELECT {",".join(keys+measures)} FROM ({parent}) WHERE {clause} GROUP BY {",".join(keys)}'
        return f'({statement})' if as_relation else statement
    raise HTTPException(422, '지원하지 않는 데이터 정의입니다.')
