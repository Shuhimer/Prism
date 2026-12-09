"""Bounded, read-only snapshots from administrator-approved lake and service sources."""
import json
import os
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import pyarrow as pa
import pyarrow.parquet as pq
from fastapi import HTTPException

from . import imports
from .features.connections.schemas import REST_MAX_PAGES
from .features.connections.repository import credential

KINDS = {'iceberg', 'delta', 'bigquery', 'athena', 'rest'}


def _entry(spec):
    from .connectors import config, source
    entry = config().get(spec['connection'])
    if not entry or entry['kind'] not in KINDS:
        raise HTTPException(422, '등록된 연결을 선택해 주세요.')
    source(spec['connection'], entry['kind'])
    if spec['table'] not in entry.get('tables', []):
        raise HTTPException(403, '허용된 테이블 또는 리소스를 선택해 주세요.')
    return entry


def _athena_schema(columns):
    types = {'boolean':pa.bool_(),'tinyint':pa.int64(),'smallint':pa.int64(),'integer':pa.int64(),'int':pa.int64(),'bigint':pa.int64(),'float':pa.float64(),'real':pa.float64(),'double':pa.float64()}
    fields = []
    for column in columns:
        name = column['Name']
        dtype = column['Type'].lower()
        if dtype.startswith(('array', 'map', 'row', 'struct')):
            raise HTTPException(422, 'Athena 중첩 열은 지원하지 않습니다.')
        fields.append(pa.field(name, types.get(dtype, pa.string())))
    if not fields or len({field.name for field in fields}) != len(fields):
        raise HTTPException(422, 'Athena 열 이름을 확인해 주세요.')
    return pa.schema(fields)


def _athena_rows(rows, schema):
    records = []
    for row in rows:
        values = [cell.get('VarCharValue') for cell in row['Data']]
        record = {}
        for field, value in zip(schema, values):
            if value is not None and pa.types.is_boolean(field.type): value = value.lower() == 'true'
            elif value is not None and pa.types.is_integer(field.type): value = int(value)
            elif value is not None and pa.types.is_floating(field.type): value = float(value)
            record[field.name] = value
        records.append(record)
    if records: yield pa.RecordBatch.from_pylist(records, schema=schema)


def _batches(spec, entry, deadline):
    from .features.connections.repository import require_cloud_access
    require_cloud_access(entry)
    kind = entry['kind']
    table = spec['table']
    timeout = spec['timeout_seconds']
    if kind == 'iceberg':
        from pyiceberg.catalog import load_catalog
        properties = dict(entry.get('catalog_properties', {}))
        if any(not isinstance(k, str) or not isinstance(v, str) for k, v in properties.items()):
            raise HTTPException(503, 'Iceberg catalog 설정을 확인해 주세요.')
        value=credential(entry,'credential',False)
        if value: properties['credential'] = value
        catalog = load_catalog(spec['connection'], **properties)
        iceberg = catalog.load_table(table)
        snapshot = iceberg.current_snapshot()
        if snapshot is None:
            raise HTTPException(422, 'Iceberg 테이블에 스냅샷이 없습니다.')
        yield from iceberg.scan(snapshot_id=snapshot.snapshot_id).to_arrow_batch_reader()
    elif kind == 'delta':
        from deltalake import DeltaTable
        uri = entry.get('tables_map', {}).get(table)
        if not isinstance(uri, str) or not uri:
            raise HTTPException(503, 'Delta 테이블 위치가 설정되지 않았습니다.')
        options = dict(entry.get('storage_options', {}))
        if any(not isinstance(k, str) or not isinstance(v, str) for k, v in options.items()):
            raise HTTPException(503, 'Delta 저장소 설정을 확인해 주세요.')
        delta = DeltaTable(uri, storage_options=options)
        yield from delta.to_pyarrow_dataset().to_batches(batch_size=8192)
    elif kind == 'bigquery':
        from google.cloud import bigquery
        if len(table.split('.')) != 3 or not all(part.replace('_', '').replace('-', '').isalnum() for part in table.split('.')):
            raise HTTPException(503, 'BigQuery 테이블 설정을 확인해 주세요.')
        client = bigquery.Client(project=entry.get('billing_project'))
        at = datetime.now(timezone.utc).isoformat()
        query = f'SELECT * FROM `{table}` FOR SYSTEM_TIME AS OF TIMESTAMP("{at}")'
        job_config = bigquery.QueryJobConfig(maximum_bytes_billed=int(entry.get('maximum_bytes_billed', 10 * 1024**3)), use_query_cache=False)
        job = client.query(query, job_config=job_config, location=entry.get('location'), timeout=timeout)
        rows = job.result(timeout=max(1, deadline - time.monotonic()), page_size=8192)
        if entry.get('use_storage_api', True) and hasattr(rows, 'to_arrow_iterable'):
            from google.cloud import bigquery_storage
            storage_client = bigquery_storage.BigQueryReadClient()
            try:
                yield from rows.to_arrow_iterable(bqstorage_client=storage_client, max_queue_size=2, max_stream_count=1, timeout=max(1, deadline-time.monotonic()))
            finally:
                storage_client.transport.close()
        else:
            yield from _record_pages((dict(row.items()) for row in rows), deadline)
    elif kind == 'athena':
        import boto3
        catalog, database, name = table.split('.') if table.count('.') == 2 else ('', '', '')
        if not all(part.replace('_', '').isalnum() for part in (catalog, database, name)):
            raise HTTPException(503, 'Athena 테이블 설정을 확인해 주세요.')
        workgroup = entry.get('workgroup')
        output = entry.get('output_location')
        if not workgroup or not isinstance(output, str) or not output.startswith('s3://'):
            raise HTTPException(503, 'Athena workgroup 또는 결과 위치를 설정해 주세요.')
        client = boto3.client('athena', region_name=entry.get('region'), config=__import__('botocore.config', fromlist=['Config']).Config(connect_timeout=timeout, read_timeout=timeout, retries={'max_attempts': 2}))
        query = 'SELECT * FROM ' + '.'.join('"' + part + '"' for part in (catalog, database, name))
        response = client.start_query_execution(QueryString=query, WorkGroup=workgroup, ResultConfiguration={'OutputLocation':output})
        query_id = response['QueryExecutionId']
        try:
            while True:
                if time.monotonic() > deadline:
                    raise HTTPException(504, 'Athena 조회 시간이 초과되었습니다.')
                state = client.get_query_execution(QueryExecutionId=query_id)['QueryExecution']['Status']['State']
                if state == 'SUCCEEDED': break
                if state in {'FAILED', 'CANCELLED'}: raise HTTPException(422, 'Athena 조회가 완료되지 않았습니다.')
                time.sleep(min(1, max(0, deadline-time.monotonic())))
            token = None
            first = True
            while True:
                if time.monotonic() > deadline: raise HTTPException(504, 'Athena 결과 읽기 시간이 초과되었습니다.')
                args = {'QueryExecutionId':query_id, 'MaxResults':1000}
                if token: args['NextToken'] = token
                page = client.get_query_results(**args)
                schema = _athena_schema(page['ResultSet']['ResultSetMetadata']['ColumnInfo'])
                values = page['ResultSet']['Rows']
                if first: values = values[1:]; first = False
                yield from _athena_rows(values, schema)
                token = page.get('NextToken')
                if not token: break
        finally:
            if time.monotonic() > deadline:
                client.stop_query_execution(QueryExecutionId=query_id)
    else:
        import requests
        base = entry.get('base_url')
        if not isinstance(base, str) or urlparse(base).scheme != 'https' or not urlparse(base).netloc or urlparse(base).username or urlparse(base).password:
            raise HTTPException(503, 'HTTPS REST 기준 URL을 설정해 주세요.')
        path = entry.get('resources', {}).get(table)
        if not isinstance(path, str) or not path.startswith('/') or path.startswith('//') or '#' in path or '..' in path.split('/'):
            raise HTTPException(503, 'REST 리소스 경로를 확인해 주세요.')
        headers = {'Accept': 'application/json'}
        token=credential(entry,'token',False)
        if token: headers['Authorization'] = 'Bearer ' + token
        cursor = None
        seen = set()
        from .net_safety import safe_session, validate_endpoint
        validate_endpoint(base)
        with safe_session() as session:
            for _ in range(int(entry.get('max_pages', REST_MAX_PAGES))):
                if time.monotonic() > deadline: raise HTTPException(504, 'REST 조회 시간이 초과되었습니다.')
                params = {'cursor':cursor} if cursor else None
                with session.get(base.rstrip('/') + path, params=params, headers=headers, timeout=min(timeout, max(1, deadline-time.monotonic())), allow_redirects=False, stream=True) as response:
                    response.raise_for_status()
                    if response.is_redirect: raise HTTPException(422, 'REST 리다이렉트는 허용되지 않습니다.')
                    if int(response.headers.get('Content-Length', '0')) > int(os.environ.get('PRISM_CONNECTOR_MAX_BYTES', str(5*1024**3))): raise HTTPException(413, 'REST 응답이 너무 큽니다.')
                    chunks = []
                    size = 0
                    for chunk in response.iter_content(1024*1024):
                        size += len(chunk)
                        if size > 16*1024**2: raise HTTPException(413, 'REST 페이지는 16 MiB를 넘을 수 없습니다.')
                        chunks.append(chunk)
                    payload = json.loads(b''.join(chunks))
                records = payload if isinstance(payload, list) else payload.get('items') if isinstance(payload, dict) else None
                if not isinstance(records, list) or any(not isinstance(row, dict) for row in records): raise HTTPException(422, 'REST 응답의 items 배열을 확인해 주세요.')
                yield from _record_pages(iter(records), deadline)
                cursor = payload.get('next_cursor') if isinstance(payload, dict) else None
                if not cursor: break
                if not isinstance(cursor, str) or len(cursor) > 2048 or cursor in seen: raise HTTPException(422, 'REST 페이지 커서를 확인해 주세요.')
                seen.add(cursor)
            else: raise HTTPException(413, 'REST 페이지 수 제한을 초과했습니다.')


def _record_pages(records, deadline):
    batch = []
    for row in records:
        if time.monotonic() > deadline: raise HTTPException(504, '연결 조회 시간이 초과되었습니다.')
        batch.append(row)
        if len(batch) >= 8192:
            yield pa.RecordBatch.from_pylist(batch); batch = []
    if batch: yield pa.RecordBatch.from_pylist(batch)


def import_table(spec):
    from .connectors import temporary
    entry = _entry(spec)
    deadline = time.monotonic() + spec.get('timeout_seconds', 60)
    path = temporary('.parquet')
    writer = None
    schema = None
    count = 0
    max_rows = int(os.environ.get('PRISM_CONNECTOR_MAX_ROWS', '100000000'))
    max_bytes = int(os.environ.get('PRISM_CONNECTOR_MAX_BYTES', str(5*1024**3)))
    try:
        for batch in _batches(spec, entry, deadline):
            if time.monotonic() > deadline: raise HTTPException(504, '연결 조회 시간이 초과되었습니다.')
            if not batch.num_rows: continue
            if any(pa.types.is_struct(field.type) or pa.types.is_list(field.type) or pa.types.is_map(field.type) for field in batch.schema): raise HTTPException(422, '중첩 열은 지원하지 않습니다.')
            if writer is None:
                schema = batch.schema
                writer = pq.ParquetWriter(path, schema, compression='zstd')
            if batch.schema != schema: batch = pa.Table.from_batches([batch]).cast(schema).to_batches()[0]
            writer.write_batch(batch)
            count += batch.num_rows
            if count > max_rows or path.stat().st_size > max_bytes: raise HTTPException(413, '연결 스냅샷 크기 한도를 초과했습니다.')
        if not count: raise HTTPException(422, '원본에 데이터 행이 없습니다.')
        writer.close(); writer = None
        if path.stat().st_size > max_bytes: raise HTTPException(413, '연결 스냅샷 크기 한도를 초과했습니다.')
        return imports.ingest(spec['name'], path, True)
    except HTTPException: raise
    except Exception as exc: raise HTTPException(422, '원본을 가져오지 못했습니다. 연결 설정과 열 자료형을 확인해 주세요.') from exc
    finally:
        if writer: writer.close()
        path.unlink(missing_ok=True)
