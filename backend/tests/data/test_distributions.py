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


def summarize(values, *, numeric, spec):
    import polars as pl

    frame = pl.DataFrame(
        {"value": pl.Series(values, dtype=pl.Float64 if numeric else pl.String)}
    ).lazy()
    return d.aggregate(frame, numeric=numeric, spec=spec)


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_VIZ_MODE", "local")
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "catalog.db")


def test_numeric_boundaries_missing_invalid_and_extremes():
    spec = d.DistributionRequest(column="x", bins=2)
    result = summarize(
        [0, 1, 2, None, float("inf"), float("nan"), float("-inf")],
        numeric=True,
        spec=spec,
    )
    assert [b["count"] for b in result["bins"]] == [1, 2]
    assert result["bins"][-1]["upper_inclusive"] is True
    assert result["missing_count"] == 1 and result["invalid_count"] == 3
    assert (
        result["valid_count"] + result["missing_count"] + result["invalid_count"]
        == result["analyzed_rows"]
        == 7
    )
    result = summarize([-1e308, 1e308], numeric=True, spec=spec)
    assert all(
        math.isfinite(b["lower"]) and math.isfinite(b["upper"]) for b in result["bins"]
    )
    assert sum(b["count"] for b in result["bins"]) == 2


@pytest.mark.parametrize(
    "values,counts", [([4, 4, 4], [3]), ([None, None], []), ([], [])]
)
def test_constant_empty_all_missing(values, counts):
    result = summarize(values, numeric=True, spec=d.DistributionRequest(column="x"))
    assert [b["count"] for b in result["bins"]] == counts
    assert result["missing_count"] == sum(v is None for v in values)


def test_categories_other_and_denominator():
    result = summarize(
        ["a", "a", "b", "c", None],
        numeric=False,
        spec=d.DistributionRequest(column="x", top_n=1),
    )
    assert result["categories"] == [{"value": "a", "count": 2, "percentage": 40.0}]
    assert result["other_count"] == 2 and result["missing_count"] == 1
    assert (
        sum(c["count"] for c in result["categories"])
        + result["other_count"]
        + result["missing_count"]
        == result["denominator"]
    )


def test_route_wide_column_is_bounded_without_profile_fallback(local, monkeypatch):
    # Build the immutable wide fixture directly: ingestion profiling is unrelated
    # to this read endpoint and would dominate the test.
    import polars as pl

    dataset = {"id": "wide"}
    path = storage.catalog_path().parent / "wide.parquet"
    pl.DataFrame({f"c{i}": list(range(1100)) for i in range(305)}).write_parquet(path)
    profile = {
        "rows": 1100,
        "columns": [{"name": f"c{i}", "dtype": "BIGINT"} for i in range(305)],
    }
    with storage.connect() as connection:
        connection.execute(
            "INSERT INTO datasets (id,name,created_at,rows,columns,content,definition,profile_json) VALUES (?,?,?,?,?,?,?,?)",
            (
                "wide",
                "wide",
                "2026-01-01",
                1100,
                305,
                b"",
                json.dumps({"kind": "file", "path": "wide.parquet"}),
                json.dumps(profile),
            ),
        )
    from app import execution

    monkeypatch.setattr(
        execution, "profile", lambda *_: pytest.fail("Must not profile full source")
    )
    result = dataset_distribution(
        dataset["id"],
        d.DistributionRequest(column="c304", mode="first", row_limit=1000),
    )
    assert result["analyzed_rows"] == 1000
    assert result["total_rows"] == 1100 and result["coverage"] == "partial"
    assert result["observation_basis"] == "first"
    assert sum(b["count"] for b in result["bins"]) == 1000
    with pytest.raises(HTTPException) as exc:
        dataset_distribution(
            dataset["id"], d.DistributionRequest(column="unknown", mode="first")
        )
    assert exc.value.status_code == 422
    with pytest.raises(ValidationError):
        d.DistributionRequest(column="c0", bins=1000)


def test_local_full_and_authorization(local, monkeypatch):
    dataset = storage.save("small", pd.DataFrame({"cat": ["a", "b", None]}))
    result = d.distribution(dataset["id"], d.DistributionRequest(column="cat"))
    assert result["coverage"] == "full" and result["denominator"] == 3

    def denied(*_):
        raise HTTPException(403, "forbidden")

    monkeypatch.setattr(d.assets, "visible", denied)
    with pytest.raises(HTTPException) as exc:
        d.distribution(dataset["id"], d.DistributionRequest(column="cat"))
    assert exc.value.status_code == 403


def test_literal_other_missing_are_regular_categories():
    result = summarize(
        ["Other", "Other", "Missing", "tail", None],
        numeric=False,
        spec=d.DistributionRequest(column="x", top_n=2),
    )
    assert result["categories"] == [
        {"value": "Other", "count": 2, "percentage": 40.0},
        {"value": "Missing", "count": 1, "percentage": 20.0},
    ]
    assert result["other_count"] == 1 and result["missing_count"] == 1


def test_cluster_admission_and_worker_pins(monkeypatch):
    from app import accounts
    from app.features.datasets import api
    from app.cluster import operations, repository

    assert "distribution" in repository.KINDS
    monkeypatch.setattr(api, "enabled", lambda: True)
    checked = []
    monkeypatch.setattr(api.service, "check_read_access", checked.append)
    admitted = []
    monkeypatch.setattr(api, "enqueue", lambda *args: admitted.append(args))
    spec = d.DistributionRequest(column="x")
    api.dataset_distribution("logical", spec, "key")
    assert checked == ["logical"]
    assert admitted == [
        ("distribution", {"identifier": "logical", "spec": spec.model_dump()}, "key")
    ]
    monkeypatch.setattr(accounts, "assert_active", lambda: None)
    observed = []

    def work(identifier, request, *, worker):
        observed.append((identifier, request.column, worker, dict(storage._pins.get())))
        return {"analyzed_rows": 10}

    monkeypatch.setattr(d, "distribution", work)
    result = operations.execute(
        "distribution",
        {
            "identifier": "logical",
            "spec": spec.model_dump(),
            "_dataset_pins": {"logical": "v1"},
        },
    )
    assert result == {"value": {"analyzed_rows": 10}}
    assert observed == [("logical", "x", True, {"logical": "v1"})]
    assert storage._pins.get() is None

    def deny(*_):
        raise HTTPException(403, "revoked")

    monkeypatch.setattr(api.service, "check_read_access", deny)
    with pytest.raises(HTTPException):
        api.dataset_distribution("logical", spec, "key2")
    assert len(admitted) == 1
    monkeypatch.setattr(accounts, "assert_active", deny)
    with pytest.raises(HTTPException):
        operations.execute(
            "distribution", {"identifier": "logical", "spec": spec.model_dump()}
        )
    assert len(observed) == 1


def test_local_virtual_admission_uses_job_and_records_dataset_reference(monkeypatch):
    from app import jobs
    from app.features.datasets import api

    monkeypatch.setattr(api, "enabled", lambda: False)
    monkeypatch.setattr(d.assets, "visible", lambda *_: None)
    monkeypatch.setattr(storage, "definition", lambda _: {"kind": "join"})
    authorized = []
    monkeypatch.setattr(
        storage, "authorize_payload", lambda payload: authorized.append(payload)
    )
    submitted = []

    def submit(*args):
        submitted.append(args)
        return {"id": "job", "status": "queued"}

    monkeypatch.setattr(jobs, "submit", submit)
    spec = d.DistributionRequest(column="beyond_preview")
    response = api.dataset_distribution("virtual", spec)
    assert response.status_code == 202
    assert submitted == [("distribution", d.distribution_job, "virtual", spec)]
    assert authorized == [{"identifier": "virtual"}]
    assert jobs.dataset_references("distribution", ("virtual", spec)) == {
        "identifier": "virtual"
    }


def test_worker_projects_arbitrary_virtual_column(monkeypatch):
    import polars as pl
    from app import polars_engine
    from app.cluster import repository

    monkeypatch.setattr(polars_engine,"unsafe_reason",lambda *_:None)
    monkeypatch.setattr(d.assets, "visible", lambda *_: None)
    monkeypatch.setattr(storage, "resolve_identifier", lambda identifier: identifier)
    monkeypatch.setattr(storage, "definition", lambda _: {"kind": "join"})
    authorized = []
    monkeypatch.setattr(
        storage, "authorize_payload", lambda payload: authorized.append(payload)
    )
    monkeypatch.setattr(
        repository, "dataset_row", lambda _: {"profile": {"rows": 2000}}
    )
    monkeypatch.setattr(
        polars_engine,
        "source",
        lambda *args, **kwargs: pl.DataFrame({"later_column": range(2000)}).lazy(),
    )
    result = d.distribution(
        "virtual",
        d.DistributionRequest(column="later_column", mode="first", row_limit=1000),
        worker=True,
    )
    assert result["analyzed_rows"] == 1000 and result["coverage"] == "partial"
    assert result["status"] == "ready" and result["valid_count"] == 1000
    assert authorized == [{"identifier": "virtual"}]


def test_http_distribution_shape_and_validation(local):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.features.datasets.api import router

    dataset = storage.save("http", pd.DataFrame({"category": ["Other", "a", None]}))
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        response = client.post(
            f"/api/datasets/{dataset['id']}/distribution",
            json={"column": "category", "top_n": 1, "mode": "first"},
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["coverage"] == "full" and result["denominator"] == 3
        assert result["missing_count"] == 1 and result["other_count"] == 1
        assert (
            client.post(
                f"/api/datasets/{dataset['id']}/distribution",
                json={"column": "category", "bins": 51},
            ).status_code
            == 422
        )


@pytest.mark.parametrize(
    "rows,expected_mode,expected_count",
    [(0, "all", 0), (100000, "all", 100000), (100001, "random", 10000)],
)
def test_automatic_threshold(local, monkeypatch, rows, expected_mode, expected_count):
    import polars as pl

    dataset = storage.save(
        "threshold", pl.DataFrame({"x": range(max(1, rows))}).to_pandas()
    )
    if rows == 0:
        from app import polars_engine

        monkeypatch.setattr(
            polars_engine,
            "source",
            lambda *a, **kw: pl.DataFrame({"x": pl.Series([], dtype=pl.Int64)}).lazy(),
        )
    result = d.distribution(dataset["id"], d.DistributionRequest(column="x"))
    assert result["observation_basis"] == expected_mode
    assert result["analyzed_rows"] == expected_count
    assert result["total_rows"] == rows
    assert sum(b["count"] for b in result["bins"]) == expected_count


@pytest.mark.parametrize(
    "mode,low,high", [("first", 0, 9), ("last", 90, 99), ("all", 0, 99)]
)
def test_explicit_row_windows(local, mode, low, high):
    dataset = storage.save("ordered", pd.DataFrame({"x": range(100)}))
    result = d.distribution(
        dataset["id"], d.DistributionRequest(column="x", mode=mode, row_limit=10)
    )
    assert result["bins"][0]["lower"] == low and result["bins"][-1]["upper"] == high
    assert result["analyzed_rows"] == (100 if mode == "all" else 10)
    assert result["coverage"] == ("full" if mode == "all" else "partial")


def test_random_shared_rows_repeatable_and_oversized(local):
    dataset = storage.save("random", pd.DataFrame({"a": range(1000), "b": range(1000)}))

    def get(column="a", n=50):
        return d.distribution(
            dataset["id"],
            d.DistributionRequest(column=column, mode="random", row_limit=n),
        )

    a, b = get(), get("b")
    assert a["bins"] == b["bins"] == get()["bins"]
    assert a["analyzed_rows"] == 50 and a["bins"][-1]["upper"] > 100
    assert get(n=10000)["coverage"] == "full"
    for mode in ["first", "last", "random"]:
        result = d.distribution(
            dataset["id"], d.DistributionRequest(column="a", mode=mode, row_limit=10000)
        )
        assert result["analyzed_rows"] == 1000


def test_full_aggregation_matches_reference_without_collecting_source(
    local, monkeypatch
):
    import polars as pl
    from app import polars_engine as p

    dataset = storage.save(
        "full",
        pd.DataFrame(
            {
                "x": [0.0, 1.0, 2.0, None, float("inf"), float("nan")],
                "cat": ["a", "a", "b", "c", None, "d"],
            }
        ),
    )
    original = p.collect

    def bounded(plan):
        result = original(plan)
        assert result.height <= 2 or result.width > 1, "Never collect source rows"
        return result

    monkeypatch.setattr(p, "collect", bounded)
    result = d.distribution(
        dataset["id"], d.DistributionRequest(column="x", mode="all", bins=2)
    )
    assert result["valid_count"] == 3 and result["analyzed_rows"] == 6
    assert result["missing_count"] + result["invalid_count"] == 3
    result = d.distribution(
        dataset["id"], d.DistributionRequest(column="cat", mode="all", top_n=2)
    )
    assert [c["value"] for c in result["categories"]] == ["a", "b"]
    assert [c["count"] for c in result["categories"]] == [2, 1]
    assert [c["percentage"] for c in result["categories"]] == pytest.approx(
        [100 / 3, 100 / 6]
    )
    assert result["other_count"] == 2 and result["missing_count"] == 1


@pytest.mark.parametrize(
    "payload", [{"mode": "recent"}, {"row_limit": 0}, {"row_limit": 1000001}]
)
def test_invalid_scope(payload):
    with pytest.raises(ValidationError):
        d.DistributionRequest(column="x", **payload)


@pytest.mark.parametrize("mode", ["all", "random", "last", "auto"])
def test_materialized_non_head_queries_use_persistent_jobs(local, monkeypatch, mode):
    from app import jobs

    dataset = storage.save("job-source", pd.DataFrame({"x": [1, 2, 3]}))
    submitted = []

    def submit(*args):
        submitted.append(args)
        return {"id": "job", "status": "queued"}

    monkeypatch.setattr(jobs, "submit", submit)
    spec = d.DistributionRequest(column="x", mode=mode)
    assert dataset_distribution(dataset["id"], spec).status_code == 202
    assert submitted == [("distribution", d.distribution_job, dataset["id"], spec)]


@pytest.mark.parametrize('mode',['all','random','first','last'])
def test_distribution_spill_engine_preserves_scope_and_counts(local,monkeypatch,mode):
    from app import polars_engine
    data=storage.save('spill',pd.DataFrame({'x':list(range(300))+[None]*10,'category':['a']*100+['b']*200+[None]*10}))
    spec=d.DistributionRequest(column='x',mode=mode,row_limit=70,bins=7)
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    normal=d.distribution(data['id'],spec)
    monkeypatch.setattr(polars_engine,'unsafe_reason',lambda *_:'forced spill fixture')
    spill=d.distribution(data['id'],spec)
    assert spill['engine']=='duckdb' and spill['fallback_reason']=='forced spill fixture'
    for key in ['total_rows','analyzed_rows','missing_count','invalid_count','valid_count','bins','coverage']:
        assert spill[key]==normal[key],key


def test_high_cardinality_full_category_page_uses_spill(local,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    values=[f'key-{index:06}' for index in range(250_000)]
    data=storage.save('categorical spill',pd.DataFrame({'category':values+[values[0],None]}))
    full=d.distribution(data['id'],d.DistributionRequest(column='category',mode='all',top_n=2,category_offset=1))
    assert full['engine']=='duckdb' and full['fallback_reason']
    assert full['category_total']==len(values) and full['missing_count']==1
    assert full['coverage']=='full' and full['has_more_categories']
    assert [(row['value'],row['count']) for row in full['categories']]==[(values[1],1),(values[2],1)]
    assert full['other_count']==len(values)-1
    sample=d.distribution(data['id'],d.DistributionRequest(column='category',mode='random',row_limit=100))
    assert sample['engine']=='polars' and sample['analyzed_rows']==100


@pytest.mark.parametrize('profile',[None,{'rows':250_000,'columns':[{'name':'category','dtype':'VARCHAR','unique':None}]}])
def test_full_text_distribution_with_unknown_cardinality_spills_without_profiling(local,monkeypatch,profile):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    dataset=storage.save('legacy categories',pd.DataFrame({'category':['b','a','a',None]}))
    with storage.connect() as connection:
        connection.execute('UPDATE datasets SET profile_json=? WHERE id=?',
                           (json.dumps(profile) if profile is not None else None,dataset['id']))
    monkeypatch.setattr(storage,'get',lambda *_a,**_kw:pytest.fail('Full profiling was requested'))
    result=d.distribution(dataset['id'],d.DistributionRequest(column='category',mode='all',top_n=1))
    assert result['engine']=='duckdb' and result['category_total']==2
    assert result['categories'][0]['value']=='a' and result['categories'][0]['count']==2


@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_related_distribution_uses_pinned_logical_target(local,monkeypatch,backend):
    from app import managed_sources
    from app.features.relationships import service
    from app.features.relationships.schemas import Graph

    choice=storage.save('choice',pd.DataFrame({'key':[1,2],'region':['East','West']}))['id']
    pinned=storage.save('pinned',pd.DataFrame({'key':[1,2],'category':['old-east','old-west']}))['id']
    current=storage.save('current',pd.DataFrame({'key':[1,2],'category':['new-east','new-west']}))['id']
    original=managed_sources.resolve
    monkeypatch.setattr(managed_sources,'resolve',lambda identifier,**kwargs:
                        (current,{'name':'Logical'}) if identifier=='logical' else original(identifier,**kwargs))
    revision=service.save(Graph(relationships=[{'id':'linked','source':choice,'target':'logical',
                          'keys':[{'source':'key','target':'key'}]}])).revision
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    spec=d.DistributionRequest(column='category',mode='all',relationship_revision=revision,
        related_filters=[{'dataset_id':choice,'filters':[{'column':'region','operator':'in','values':['East']}]}])
    with storage.pin_scope({'logical':pinned}):
        result=d.distribution('logical',spec)
    assert result['engine']==backend and result['version_id']==pinned
    assert result['total_rows']==1 and result['categories'][0]['value']=='old-east'


def test_spill_join_random_columns_share_canonical_observations(local,monkeypatch):
    from app import relational,polars_engine
    from app.query_models import JoinSpec
    left=storage.save('left',pd.DataFrame({'key':list(range(1000))[::-1],'a':list(range(1000))[::-1]}))
    right=storage.save('right',pd.DataFrame({'key':range(1000),'b':range(1000)}))
    joined=relational.create_join(JoinSpec(name='sample join',left_id=left['id'],right_id=right['id'],keys=[{'left':'key','right':'key'}]))
    monkeypatch.setattr(polars_engine,'unsafe_reason',lambda *_:'forced join spill')
    results=[d.distribution(joined['id'],d.DistributionRequest(column=column,mode='random',row_limit=50)) for column in ['a','b','a']]
    assert results[0]['bins']==results[1]['bins']==results[2]['bins']

@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_header_summary_filters_before_aggregation_and_sampling(local,monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    data=storage.save('header summary',pd.DataFrame({'group':['a','b','a','b'],'x':[1,100,3,200]}))
    spec=d.DistributionRequest(column='x',mode='all',table_filters=[{'column':'group','operator':'eq','value':'a'}])
    result=d.distribution(data['id'],spec)
    assert result['total_rows']==result['analyzed_rows']==2
    assert sum(bin['count'] for bin in result['bins'])==2
    assert min(bin['lower'] for bin in result['bins'])==1
    assert max(bin['upper'] for bin in result['bins'])==3
    empty=d.distribution(data['id'],d.DistributionRequest(column='x',table_filters=[{'column':'x','operator':'gt','value':'1000'}]))
    assert empty['analyzed_rows']==0 and empty['valid_count']==0
    with pytest.raises(HTTPException):
        d.distribution(data['id'],d.DistributionRequest(column='x',table_filters=[{'column':'hidden','operator':'eq','value':'a'}]))


def test_shared_header_summary_checks_summary_and_filter_columns():
    from app.cluster.shared_boards import TableDistributionBody,validate_table_distribution,scoped_job
    widget={'tableColumns':['shown']}
    validate_table_distribution(widget,TableDistributionBody(column='shown'))
    for body in [TableDistributionBody(column='hidden'),TableDistributionBody(column='shown',table_filters=[{'column':'hidden','operator':'eq','value':'a'}])]:
        with pytest.raises(HTTPException):validate_table_distribution(widget,body)
    job={'id':'j','kind':'distribution','status':'succeeded','created_at':'','updated_at':'','error':None,'result':{'value':{'dataset_id':'private','version_id':'physical','column':'shown','bins':[]}}}
    value=scoped_job(job,'g')['result']['value']
    assert value=={'column':'shown','bins':[]}
    assert job['result']['value']['dataset_id']=='private'

@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_category_popup_paging_search_and_filtered_counts(local,monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    data=storage.save('category popup',pd.DataFrame({'category':[f'value_{i:02d}' for i in range(75)]*2+['literal%_value'],'amount':range(151)}))
    def get(**kw):return d.distribution(data['id'],d.DistributionRequest(column='category',mode='all',**kw))
    first=get(top_n=50);second=get(top_n=50,category_offset=50)
    assert first['category_total']==second['category_total']==76
    assert len(first['categories'])==50 and first['has_more_categories']
    assert len(second['categories'])==26 and not second['has_more_categories']
    assert not set(item['value'] for item in first['categories'])&set(item['value'] for item in second['categories'])
    searched=get(category_search='%_')
    assert searched['category_total']==1 and searched['categories'][0]['value']=='literal%_value'
    filtered=get(table_filters=[{'column':'category','operator':'in','values':['value_74']}],category_search='value_')
    assert filtered['category_total']==1 and filtered['categories'][0]['count']==2


def test_decimal_distribution_remains_numeric_and_json_serializable():
    from decimal import Decimal
    import polars as pl
    frame=pl.DataFrame({'value':[Decimal('1.25'),Decimal('2.50'),None]}).lazy()
    result=d.aggregate(frame,numeric=True,spec=d.DistributionRequest(column='amount',bins=2))
    assert result['valid_count']==2 and result['missing_count']==1
    assert [item['count'] for item in result['bins']]==[1,1]
    json.dumps(result,allow_nan=False)


@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_binary_distribution_has_explicit_unavailable_contract(local,monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    dataset=storage.save('binary',pd.DataFrame({'binary':[b'a',b'b',None],'scalar':[1,2,3]}))
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    result=d.distribution(dataset['id'],d.DistributionRequest(column='binary'))
    assert result['status']=='unavailable' and result['reason']=='unsupported_type'
    assert result['column']=='binary' and result['dataset_id']==dataset['id']
    assert d.distribution(dataset['id'],d.DistributionRequest(column='scalar'))['status']=='ready'


def test_sql_unavailable_preserves_logical_dataset_identity(local,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    dataset=storage.save('binary version',pd.DataFrame({'binary':[b'a',None]}))
    physical=dataset['id'];original=storage.resolve_identifier
    monkeypatch.setattr(storage,'resolve_identifier',lambda key:physical if key=='logical-source' else original(key))
    monkeypatch.setattr(d.assets,'visible',lambda *_:None)
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','duckdb')
    result=d.distribution('logical-source',d.DistributionRequest(column='binary'))
    assert result['dataset_id']=='logical-source'
    assert result['version_id']==physical and result['status']=='unavailable'


def test_categorical_page_reuses_grouping_and_preserves_total(monkeypatch):
    import polars as pl
    from app import polars_engine as p
    from app.features.datasets.distributions import aggregate, DistributionRequest
    original=p.collect
    calls=[]
    def counted(frame):
        calls.append(1)
        return original(frame)
    monkeypatch.setattr(p,'collect',counted)
    frame=pl.DataFrame({'value':['b','a','a','c',None]}).lazy()
    result=aggregate(frame,numeric=False,spec=DistributionRequest(column='value',top_n=1,category_offset=1))
    assert len(calls)==2  # statistics + one grouped/page query
    assert result['category_total']==3 and result['has_more_categories']
    assert result['categories'][0]['value']=='b' and result['other_count']==3
    empty=aggregate(frame,numeric=False,spec=DistributionRequest(column='value',category_offset=99))
    assert empty['category_total']==3 and empty['categories']==[] and not empty['has_more_categories']
