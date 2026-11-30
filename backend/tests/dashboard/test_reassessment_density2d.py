"""A constant occupied coordinate is not an invented measurement interval."""
import math
import sys
import duckdb
import pytest
from app import engine
from app.charts import ChartConfig
from app.query_models import CrossFilter
from app.features.visualization.source import Source
from app.features.visualization.distributions import density2d


@pytest.mark.parametrize('value',[1.,1e16,1e308,sys.float_info.max,-sys.float_info.max])
@pytest.mark.parametrize('both',[False,True])
def test_constant_axis_has_exact_population_and_native_equality(value,both):
    with duckdb.connect() as con:
        sql=f'SELECT {value!r}::DOUBLE AS a,'+(f'{value!r}::DOUBLE' if both else 'i::DOUBLE')+' AS b FROM range(10) t(i)'
        source=Source(con,sql,{'a':'DOUBLE','b':'DOUBLE'},ChartConfig(kind='density2d',x='a',y='b'))
        result=density2d(source,{'source_rows':10})
        assert sum(row['value'] for row in result['data'])==10
        assert result['density2d']['constant_axes']==({'x':value,'y':value} if both else {'x':value})
        for row,choice in zip(result['data'],result['selections']):
            assert row['x']==row['x_end']==value
            assert all(math.isfinite(row[k]) for k in ['x','x_end','y','y_end'])
            assert choice['conditions'][0]['lower']==choice['conditions'][0]['upper']==value
            assert choice['conditions'][0]['upper_inclusive'] is True
            where=engine.where([CrossFilter(**c) for c in choice['conditions']],source.columns)
            assert con.execute(f'SELECT count(*) FROM ({sql}) WHERE {where}').fetchone()[0]==row['value']
        if both:assert len(result['data'])==1


def test_constant_date_and_numerical_exclusions_preserve_original_filters():
    with duckdb.connect() as con:
        sql="SELECT DATE '2024-01-01' AS a,b FROM (VALUES(1.),(2.),(NULL),('Infinity'::DOUBLE)) t(b)"
        source=Source(con,sql,{'a':'DATE','b':'DOUBLE'},ChartConfig(kind='density2d',x='a',y='b'))
        result=density2d(source,{'source_rows':4})
        assert result['x_axis_type']=='time'
        assert result['density2d']['valid_rows']==2 and result['density2d']['excluded_rows']==2
        for row,choice in zip(result['data'],result['selections']):
            where=engine.where([CrossFilter(**c) for c in choice['conditions']],source.columns)
            assert con.execute(f'SELECT count(*) FROM ({sql}) WHERE {where}').fetchone()[0]==row['value']

def test_actual_api_constant_extremes_both_engines_and_native_table_replay(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts,execution
    from app.query_models import TableQuery
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'density.sqlite3')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    stream=io.BytesIO()
    pl.DataFrame({'a':[sys.float_info.max]*10,'b':[sys.float_info.max]*10}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('density.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id'];config=ChartConfig(kind='density2d',x='a',y='b')
        result=sql_charts.prepare(identifier,config)
        assert result==polars_charts.prepare(identifier,config)
        assert len(result['data'])==1 and result['data'][0]['value']==10
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
        assert response.status_code==200,response.text
        conditions=result['selections'][0]['conditions']
        table=execution.query(identifier,TableQuery(filters=[CrossFilter(**c) for c in conditions]))
        assert table['total_rows']==10
        filtered=client.post(f'/api/datasets/{identifier}/chart',json={**config.model_dump(),'cross_filters':conditions})
        assert filtered.status_code==200 and filtered.json()['density2d']['valid_rows']==10

@pytest.mark.parametrize('start',[1e16,-1e16,1e308,-1e308,0.])
def test_tight_distinct_axes_use_same_representable_edges_for_mass_and_selection(start):
    values=[start]
    for _ in range(2):values.append(math.nextafter(values[-1],math.inf))
    with duckdb.connect() as con:
        tuples=','.join(f'({value!r}::DOUBLE)' for value in values)
        sql=f'SELECT v AS a,v AS b FROM (VALUES{tuples}) t(v)'
        source=Source(con,sql,{'a':'DOUBLE','b':'DOUBLE'},ChartConfig(kind='density2d',x='a',y='b',bins=20))
        result=density2d(source,{'source_rows':3})
        assert sum(row['value'] for row in result['data'])==3
        for row,choice in zip(result['data'],result['selections']):
            assert row['x']<row['x_end'] and row['y']<row['y_end']
            where=engine.where([CrossFilter(**c) for c in choice['conditions']],source.columns)
            assert con.execute(f'SELECT count(*) FROM ({sql}) WHERE {where}').fetchone()[0]==row['value']
        for value in values:
            covered=sum((row['x']<=value<row['x_end'] or choice['conditions'][0]['upper_inclusive'] and row['x']<=value<=row['x_end']) and
                        (row['y']<=value<row['y_end'] or choice['conditions'][1]['upper_inclusive'] and row['y']<=value<=row['y_end'])
                        for row,choice in zip(result['data'],result['selections']))
            assert covered==1
        assert result['density2d']['bins_requested']==20
        assert result['density2d']['bins_actual']['x']<=2

def test_ordinary_bin_mass_matches_independent_histogram_and_full_exclusions():
    import numpy as np
    with duckdb.connect() as con:
        sql="SELECT i::DOUBLE AS a,(i%7)::DOUBLE AS b FROM range(50) t(i) UNION ALL SELECT NULL,2. UNION ALL SELECT 'Infinity'::DOUBLE,3."
        source=Source(con,sql,{'a':'DOUBLE','b':'DOUBLE'},ChartConfig(kind='density2d',x='a',y='b',bins=5))
        result=density2d(source,{'source_rows':52})
        counts,xe,ye=np.histogram2d(np.arange(50),np.arange(50)%7,bins=5)
        expected={(float(xe[i]),float(ye[j])):int(counts[i,j]) for i in range(5) for j in range(5) if counts[i,j]}
        assert {(row['x'],row['y']):row['value'] for row in result['data']}==expected
        assert result['density2d']['valid_rows']==50 and result['density2d']['excluded_rows']==2
        for row,choice in zip(result['data'],result['selections']):
            where=engine.where([CrossFilter(**c) for c in choice['conditions']],source.columns)
            assert con.execute(f'SELECT count(*) FROM ({sql}) WHERE {where}').fetchone()[0]==row['value']


@pytest.mark.parametrize('start',[1e16,1e308,0.])
def test_actual_tight_bin_api_parity_and_every_native_cell_replay(tmp_path,monkeypatch,start):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts,execution
    from app.query_models import TableQuery
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'tight-density.sqlite3')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    values=[start,math.nextafter(start,math.inf)]
    stream=io.BytesIO();pl.DataFrame({'a':values*5,'b':[float(i) for i in range(10)]}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('tight-density.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id'];config=ChartConfig(kind='density2d',x='a',y='b',bins=10)
        result=sql_charts.prepare(identifier,config)
        assert result==polars_charts.prepare(identifier,config)
        assert result['density2d']['bins_actual']['x']==1 and result['density2d']['valid_rows']==10
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
        assert response.status_code==200,response.text
        for row,choice in zip(result['data'],result['selections']):
            conditions=choice['conditions']
            table=execution.query(identifier,TableQuery(filters=[CrossFilter(**c) for c in conditions]))
            assert table['total_rows']==row['value']
            filtered=client.post(f'/api/datasets/{identifier}/chart',json={**config.model_dump(),'cross_filters':conditions})
            assert filtered.status_code==200 and filtered.json()['density2d']['valid_rows']==row['value']

def test_shared_finite_edges_supports_opposite_maxima_without_losing_mass():
    with duckdb.connect() as con:
        sql=f'SELECT a,b FROM (VALUES({-sys.float_info.max!r}::DOUBLE,{-sys.float_info.max!r}::DOUBLE),(0.,0.),({sys.float_info.max!r}::DOUBLE,{sys.float_info.max!r}::DOUBLE)) t(a,b)'
        source=Source(con,sql,{'a':'DOUBLE','b':'DOUBLE'},ChartConfig(kind='density2d',x='a',y='b',bins=20))
        result=density2d(source,{'source_rows':3})
        assert sum(row['value'] for row in result['data'])==3
        for row,choice in zip(result['data'],result['selections']):
            assert all(math.isfinite(row[k]) for k in ['x','x_end','y','y_end'])
            where=engine.where([CrossFilter(**c) for c in choice['conditions']],source.columns)
            assert con.execute(f'SELECT count(*) FROM ({sql}) WHERE {where}').fetchone()[0]==row['value']


def test_full_grid_matches_searchsorted_and_replays_values_adjacent_to_every_edge():
    from collections import Counter

    import numpy as np

    from app.features.visualization.finite_edges import finite_edges

    bins = 60
    x_edges = finite_edges(-100., 25.5, bins)
    y_edges = finite_edges(1e16, 1e16 + 512, bins)

    def probes(edges):
        return [edges[0], *(
            probe for edge in edges[1:-1] for probe in (
                math.nextafter(edge, -math.inf), edge, math.nextafter(edge, math.inf)
            )
        ), edges[-1]]

    pairs = list(zip(probes(x_edges), reversed(probes(y_edges))))
    finite_x, finite_y = zip(*pairs)
    x_indices = np.minimum(np.searchsorted(x_edges, finite_x, side='right') - 1, bins - 1)
    y_indices = np.minimum(np.searchsorted(y_edges, finite_y, side='right') - 1, bins - 1)
    expected = Counter((x_edges[i], y_edges[j]) for i, j in zip(x_indices, y_indices))
    invalid = [(None, y_edges[0]), (x_edges[-1], math.inf), (math.nan, y_edges[-1])]
    columns = {'a': 'DOUBLE', 'b': 'DOUBLE'}
    config = ChartConfig(kind='density2d', x='a', y='b', bins=bins)
    with duckdb.connect() as con:
        con.execute('CREATE TEMP TABLE coords(a DOUBLE, b DOUBLE, included BOOLEAN)')
        con.executemany('INSERT INTO coords VALUES (?, ?, true)', pairs + invalid)
        con.execute('INSERT INTO coords VALUES (-1000, 0, false)')
        sql = 'SELECT a, b FROM coords WHERE included'
        result = density2d(Source(con, sql, columns, config), {'source_rows': len(pairs + invalid)})

        assert result['density2d']['bins_actual'] == {'x': bins, 'y': bins}
        assert result['density2d']['valid_rows'] == len(pairs)
        assert result['density2d']['excluded_rows'] == len(invalid)
        assert {(row['x'], row['y']): row['value'] for row in result['data']} == expected
        for row, choice in zip(result['data'], result['selections']):
            where = engine.where([CrossFilter(**condition) for condition in choice['conditions']], columns)
            assert con.execute(f'SELECT count(*) FROM ({sql}) WHERE {where}').fetchone()[0] == row['value']
