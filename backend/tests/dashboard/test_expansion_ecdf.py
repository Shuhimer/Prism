"""Scientific contracts for full-population projected-coordinate ECDFs."""
import math

import duckdb
import pytest
from fastapi import HTTPException

from app import engine
from app.charts import ChartConfig
from app.query_models import CrossFilter
from app.features.visualization.source import Source
from app.features.visualization.ecdf import run


def compute(connection, sql, *, group='', bins=60):
    columns = {row[0]: row[1] for row in connection.execute(f'DESCRIBE SELECT * FROM ({sql})').fetchall()}
    config = ChartConfig.model_construct(kind='ecdf', y='v', group=group, bins=bins)
    source = Source(connection, sql, columns, config)
    n = connection.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]
    result = run(source, {'kind': 'ecdf', 'source_rows': n, 'total_rows': n, 'engine': 'duckdb', 'note': ''})
    return result, source


def assert_prefixes(result, source, *, every=1):
    assert len(result['data']) == len(result['selections'])
    for row, choice in list(zip(result['data'], result['selections']))[::every]:
        if row['synthetic']:
            assert not choice['conditions']
            assert row['value'] == 0
            continue
        where = engine.where([CrossFilter(**item) for item in choice['conditions']], source.columns)
        actual = source.connection.execute(f'SELECT count(*) FROM ({source.sql}) WHERE {where}').fetchone()[0]
        assert actual == row['cumulative_count']
        assert math.isfinite(row['x'])


def test_exact_ties_null_groups_and_literal_collision():
    with duckdb.connect() as con:
        con.execute('CREATE TABLE t(v DOUBLE,g VARCHAR)')
        con.executemany('INSERT INTO t VALUES (?,?)', [(1,None),(1,None),(3,None),(2,'(결측)'),(None,'(결측)'),(float('inf'),''),(4,''),(4,'null')])
        result, source = compute(con, 'SELECT * FROM t', group='g')
        assert result['distribution']['mode'] == 'exact'
        assert result['distribution']['valid_rows'] == 6
        assert result['distribution']['excluded_rows'] == 2
        points = [r for r in result['data'] if not r['synthetic']]
        assert {r['group'] for r in points} == {None, '(결측)', '', 'null'}
        assert [(r['x'],r['count'],r['value']) for r in points if r['group'] is None] == [(1,2,2/3),(3,1,1)]
        assert_prefixes(result, source)


@pytest.mark.parametrize('n,mode', [(5000,'exact'), (5001,'binned')])
def test_global_point_boundary_full_counts(n, mode):
    with duckdb.connect() as con:
        result, source = compute(con, f'SELECT i::DOUBLE AS v, (i%2)::VARCHAR AS g FROM range({n}) t(i)', group='g', bins=5)
        assert result['distribution']['mode'] == mode
        assert result['distribution']['valid_rows'] == n
        assert sum(r['count'] for r in result['data']) == n
        for group in ('0','1'):
            rows = [r for r in result['data'] if r['group'] == group]
            assert rows[-1]['value'] == 1
        if mode == 'binned':
            assert len(result['data']) <= 12
            edges = result['distribution']['edges']
            for group in ('0','1'):
                values = [float(i) for i in range(n) if str(i%2) == group]
                rows = [r for r in result['data'] if r['group']==group and not r['synthetic']]
                for i,row in enumerate(rows):
                    expected = sum(value <= edges[-1] if i==len(rows)-1 else value < row['x'] for value in values)
                    assert row['cumulative_count'] == expected
        assert_prefixes(result, source, every=97 if mode=='exact' else 1)


def test_extreme_binned_edges_and_internal_ties():
    with duckdb.connect() as con:
        sql = 'SELECT CASE WHEN i=0 THEN -1.7e308 WHEN i=5002 THEN 1.7e308 ELSE (i-2501)::DOUBLE END v FROM range(5003) t(i)'
        result, source = compute(con, sql, bins=6)
        edges=result['distribution']['edges']
        assert all(math.isfinite(v) for v in edges)
        assert all(a<b for a,b in zip(edges,edges[1:]))
        assert result['data'][-1]['value'] == 1
        assert any(row['count']==0 for row in result['data'] if not row['synthetic'])
        assert_prefixes(result, source)


def test_precision_projection_counts_and_constant():
    with duckdb.connect() as con:
        result, source = compute(con, "SELECT v FROM (VALUES (9007199254740992::HUGEINT),(9007199254740993::HUGEINT),(9007199254740994::HUGEINT)) t(v)")
        assert result['distribution']['coordinate_type'] == 'float64'
        assert result['distribution']['projection_warning']
        assert [row['count'] for row in result['data'] if not row['synthetic']] == [2,1]
        assert_prefixes(result,source)
        constant,_ = compute(con,'SELECT 42::DECIMAL(20,5) v FROM range(10000)')
        assert constant['distribution']['mode'] == 'exact'
        assert constant['data'][-1]['value'] == 1
        assert constant['data'][-1]['count'] == 10000


@pytest.mark.parametrize('groups', [12,13])
def test_group_bound_includes_null(groups):
    with duckdb.connect() as con:
        sql=f'SELECT 1::DOUBLE v, CASE WHEN i=0 THEN NULL ELSE i::VARCHAR END g FROM range({groups}) t(i)'
        if groups==13:
            with pytest.raises(HTTPException,match='12'):
                compute(con,sql,group='g')
        else:
            result,source=compute(con,sql,group='g')
            assert len(result['distribution']['group_counts'])==12
            assert_prefixes(result,source)


def test_large_population_repetition_keeps_all_counts():
    with duckdb.connect() as con:
        result,source=compute(con,'SELECT (i%10)::DOUBLE v FROM range(1000000) t(i)')
        assert result['distribution']['mode']=='exact'
        assert result['distribution']['valid_rows']==1000000
        assert result['distribution']['excluded_rows']==0
        assert sum(row['count'] for row in result['data'])==1000000
        assert len(result['data'])==11
        assert_prefixes(result,source)


def test_both_entrypoints_preserve_projected_selection_and_null_labels(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'ecdf.sqlite3')
    stream=io.BytesIO()
    pl.DataFrame({'v':[1.,1.,2.,3.,None],'g':[None,None,'(결측)','',None]}).write_parquet(stream)
    with TestClient(app) as client:
        response=client.post('/api/datasets',files={'file':('ecdf.parquet',stream.getvalue())})
        assert response.status_code==200,response.text
        identifier=response.json()['id']
        config=ChartConfig(kind='ecdf',y='v',group='g')
        first=sql_charts.prepare(identifier,config)
        second=polars_charts.prepare(identifier,config)
        assert first==second
        labels={row['group'] for row in first['data']}
        assert labels=={'(결측)','"(결측)"','""'}
        for row,choice in zip(first['data'],first['selections']):
            if row['synthetic']:continue
            filtered=client.post(f'/api/datasets/{identifier}/chart',json={'kind':'ecdf','y':'v','cross_filters':choice['conditions']})
            assert filtered.status_code==200,filtered.text
            assert filtered.json()['source_rows']==row['cumulative_count']


def test_high_distinct_prefix_proves_binned_without_full_exact_group(monkeypatch):
    queries=[]
    original_rows=Source.rows
    def record_rows(source,query):
        queries.append(query)
        return original_rows(source,query)
    monkeypatch.setattr(Source,'rows',record_rows)
    with duckdb.connect() as con:
        result,source=compute(con,'SELECT i::DOUBLE v FROM range(1000000) t(i)',bins=10)
        assert result['distribution']['mode']=='binned'
        assert result['distribution']['valid_rows']==1000000
        assert sum(row['count'] for row in result['data'])==1000000
        assert not any('GROUP BY g,v' in query for query in queries)
        assert_prefixes(result,source,every=3)


def test_late_new_distinct_values_cannot_be_classified_exact(monkeypatch):
    queries=[]
    original_rows=Source.rows
    def record_rows(source,query):
        queries.append(query)
        return original_rows(source,query)
    monkeypatch.setattr(Source,'rows',record_rows)
    with duckdb.connect() as con:
        sql='SELECT CASE WHEN i<10000 THEN 0.0 ELSE (i-9999)::DOUBLE END v FROM range(15000) t(i)'
        result,source=compute(con,sql,bins=5)
        assert result['distribution']['mode']=='binned'
        assert result['distribution']['valid_rows']==15000
        assert sum(row['count'] for row in result['data'])==15000
        assert any('GROUP BY g,v' in query for query in queries)
        assert_prefixes(result,source)
