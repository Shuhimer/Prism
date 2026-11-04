"""Bounded descriptive distribution counts and HTTP authorization contracts."""
import math
import json

import pandas as pd
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app import storage
from app.features.datasets.api import dataset_distribution
from app.features.datasets import distributions as d


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.db')


def test_numeric_boundaries_missing_invalid_and_extremes():
    spec = d.DistributionRequest(column='x', bins=2)
    result = d.summarize([0, 1, 2, None, float('inf'), float('nan'), 'bad'], numeric=True, spec=spec)
    assert [b['count'] for b in result['bins']] == [1, 2]
    assert result['bins'][-1]['upper_inclusive'] is True
    assert result['missing_count'] == 1 and result['invalid_count'] == 3
    assert result['valid_count'] + result['missing_count'] + result['invalid_count'] == result['analyzed_rows'] == 7
    result = d.summarize([-1e308, 1e308], numeric=True, spec=spec)
    assert all(math.isfinite(b['lower']) and math.isfinite(b['upper']) for b in result['bins'])
    assert sum(b['count'] for b in result['bins']) == 2


@pytest.mark.parametrize('values,counts', [([4, 4, 4], [3]), ([None, None], []), ([], [])])
def test_constant_empty_all_missing(values, counts):
    result = d.summarize(values, numeric=True, spec=d.DistributionRequest(column='x'))
    assert [b['count'] for b in result['bins']] == counts
    assert result['missing_count'] == sum(v is None for v in values)


def test_categories_other_and_denominator():
    result = d.summarize(['a', 'a', 'b', 'c', None], numeric=False, spec=d.DistributionRequest(column='x', top_n=1))
    assert result['categories'] == [{'value': 'a', 'count': 2, 'percentage': 40.0}]
    assert result['other_count'] == 2 and result['missing_count'] == 1
    assert sum(c['count'] for c in result['categories']) + result['other_count'] + result['missing_count'] == result['denominator']


def test_route_wide_column_is_bounded_without_profile_fallback(local, monkeypatch):
    # Build the immutable wide fixture directly: ingestion profiling is unrelated
    # to this read endpoint and would dominate the test.
    import polars as pl
    dataset = {'id': 'wide'}
    path = storage.catalog_path().parent / 'wide.parquet'
    pl.DataFrame({f'c{i}': list(range(1100)) for i in range(305)}).write_parquet(path)
    profile = {'rows': 1100, 'columns': [{'name': f'c{i}', 'dtype': 'BIGINT'} for i in range(305)]}
    with storage.connect() as connection:
        connection.execute('INSERT INTO datasets (id,name,created_at,rows,columns,content,definition,profile_json) VALUES (?,?,?,?,?,?,?,?)', ('wide','wide','2026-01-01',1100,305,b'',json.dumps({'kind':'file','path':'wide.parquet'}),json.dumps(profile)))
    from app import execution
    monkeypatch.setattr(execution, 'profile', lambda *_: pytest.fail('Must not profile full source'))
    result = dataset_distribution(dataset['id'], d.DistributionRequest(column='c304'))
    assert result['analyzed_rows'] == d.MAX_ROWS
    assert result['total_rows'] == 1100 and result['coverage'] == 'first_rows_preview'
    assert result['observation_basis'] == 'first_rows'
    assert sum(b['count'] for b in result['bins']) == d.MAX_ROWS
    with pytest.raises(HTTPException) as exc:
        dataset_distribution(dataset['id'], d.DistributionRequest(column='unknown'))
    assert exc.value.status_code == 422
    with pytest.raises(ValidationError):
        d.DistributionRequest(column='c0', bins=1000)


def test_local_full_and_authorization(local, monkeypatch):
    dataset = storage.save('small', pd.DataFrame({'cat': ['a', 'b', None]}))
    result = d.distribution(dataset['id'], d.DistributionRequest(column='cat'))
    assert result['coverage'] == 'full' and result['denominator'] == 3
    def denied(*_):
        raise HTTPException(403, 'forbidden')
    monkeypatch.setattr(d.assets, 'visible', denied)
    with pytest.raises(HTTPException) as exc:
        d.distribution(dataset['id'], d.DistributionRequest(column='cat'))
    assert exc.value.status_code == 403


def test_cluster_preview_does_not_materialize_source(monkeypatch):
    from app.cluster import repository
    monkeypatch.setattr(d, 'enabled', lambda: True)
    monkeypatch.setattr(d.assets, 'visible', lambda *_: None)
    monkeypatch.setattr(storage, 'resolve_identifier', lambda _: 'version-1')
    monkeypatch.setattr(storage, 'definition', lambda _: {'kind': 'file', 'object': 'remote'})
    monkeypatch.setattr(repository, 'dataset_row', lambda _: {'profile': {'rows': 999, 'columns': [{'name': 'x', 'dtype': 'DOUBLE'}, {'name': 'y', 'dtype': 'DOUBLE'}], 'preview': [{'x': 1}, {'x': None}]}})
    result = d.distribution('logical', d.DistributionRequest(column='x'))
    assert result['version_id'] == 'version-1' and result['dataset_id'] == 'logical'
    assert result['coverage'] == 'first_rows_preview' and result['analyzed_rows'] == 2
    assert result['observation_basis'] == 'cached_preview'
    result = d.distribution('logical', d.DistributionRequest(column='y'))
    assert result['status'] == 'unavailable' and result['analyzed_rows'] == 0


def test_literal_other_missing_are_regular_categories():
    result = d.summarize(['Other', 'Other', 'Missing', 'tail', None], numeric=False, spec=d.DistributionRequest(column='x', top_n=2))
    assert result['categories'] == [{'value': 'Other', 'count': 2, 'percentage': 40.0}, {'value': 'Missing', 'count': 1, 'percentage': 20.0}]
    assert result['other_count'] == 1 and result['missing_count'] == 1


def test_cluster_admission_and_worker_pins(monkeypatch):
    from app import accounts
    from app.features.datasets import api
    from app.cluster import operations, repository
    assert 'distribution' in repository.KINDS
    monkeypatch.setattr(api, 'enabled', lambda: True)
    monkeypatch.setattr(api.service, 'get', lambda _: {})
    admitted = []
    monkeypatch.setattr(api, 'enqueue', lambda *args: admitted.append(args))
    spec = d.DistributionRequest(column='x')
    api.dataset_distribution('logical', spec, 'key')
    assert admitted == [('distribution', {'identifier': 'logical', 'spec': spec.model_dump()}, 'key')]
    monkeypatch.setattr(accounts, 'assert_active', lambda: None)
    observed = []
    def work(identifier, request, *, worker):
        observed.append((identifier, request.column, worker, dict(storage._pins.get())))
        return {'analyzed_rows': 10}
    monkeypatch.setattr(d, 'distribution', work)
    result = operations.execute('distribution', {'identifier': 'logical', 'spec': spec.model_dump(), '_dataset_pins': {'logical': 'v1'}})
    assert result == {'value': {'analyzed_rows': 10}}
    assert observed == [('logical', 'x', True, {'logical': 'v1'})]
    assert storage._pins.get() is None
    def deny(*_):
        raise HTTPException(403, 'revoked')
    monkeypatch.setattr(api.service, 'get', deny)
    with pytest.raises(HTTPException):
        api.dataset_distribution('logical', spec, 'key2')
    assert len(admitted) == 1
    monkeypatch.setattr(accounts, 'assert_active', deny)
    with pytest.raises(HTTPException):
        operations.execute('distribution', {'identifier': 'logical', 'spec': spec.model_dump()})
    assert len(observed) == 1


def test_local_virtual_admission_uses_job_and_records_dataset_reference(monkeypatch):
    from app import jobs
    from app.features.datasets import api
    monkeypatch.setattr(api, 'enabled', lambda: False)
    monkeypatch.setattr(d.assets, 'visible', lambda *_: None)
    monkeypatch.setattr(storage, 'definition', lambda _: {'kind': 'join'})
    authorized = []
    monkeypatch.setattr(storage, 'authorize_payload', lambda payload: authorized.append(payload))
    submitted = []
    def submit(*args):
        submitted.append(args)
        return {'id': 'job', 'status': 'queued'}
    monkeypatch.setattr(jobs, 'submit', submit)
    spec = d.DistributionRequest(column='beyond_preview')
    response = api.dataset_distribution('virtual', spec)
    assert response.status_code == 202
    assert submitted == [('distribution', d.distribution_job, 'virtual', spec)]
    assert authorized == [{'identifier': 'virtual'}]
    assert jobs.dataset_references('distribution', ('virtual', spec)) == {'identifier': 'virtual'}


def test_worker_projects_arbitrary_virtual_column(monkeypatch):
    import polars as pl
    from app import polars_engine
    from app.cluster import repository
    monkeypatch.setattr(d, 'enabled', lambda: True)
    monkeypatch.setattr(d.assets, 'visible', lambda *_: None)
    monkeypatch.setattr(storage, 'resolve_identifier', lambda identifier: identifier)
    monkeypatch.setattr(storage, 'definition', lambda _: {'kind': 'join'})
    authorized = []
    monkeypatch.setattr(storage, 'authorize_payload', lambda payload: authorized.append(payload))
    monkeypatch.setattr(repository, 'dataset_row', lambda _: {'profile': {'rows': 2000}})
    monkeypatch.setattr(polars_engine, 'source', lambda *args, **kwargs: pl.DataFrame({'later_column': range(2000)}).lazy())
    result = d.distribution('virtual', d.DistributionRequest(column='later_column'), worker=True)
    assert result['analyzed_rows'] == 1000 and result['coverage'] == 'first_rows_preview'
    assert result['status'] == 'ready' and result['valid_count'] == 1000
    assert authorized == [{'identifier': 'virtual'}]


def test_http_distribution_shape_and_validation(local):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.features.datasets.api import router
    dataset = storage.save('http', pd.DataFrame({'category': ['Other', 'a', None]}))
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        response = client.post(f"/api/datasets/{dataset['id']}/distribution", json={'column': 'category', 'top_n': 1})
        assert response.status_code == 200, response.text
        result = response.json()
        assert result['coverage'] == 'full' and result['denominator'] == 3
        assert result['missing_count'] == 1 and result['other_count'] == 1
        assert client.post(f"/api/datasets/{dataset['id']}/distribution", json={'column': 'category', 'bins': 51}).status_code == 422
