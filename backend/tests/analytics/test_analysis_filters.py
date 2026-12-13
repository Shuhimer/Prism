"""Analysis must execute on the selected SQL population, including sampling."""
import hashlib
import json

import pandas as pd
import pytest
from fastapi import HTTPException

from app import relational, sql_analysis, storage
from app.analysis import AnalysisConfig, run as run_frame
from app.query_models import CrossFilter, JoinSpec, PivotSpec
from app.result_basis import digest


@pytest.fixture(autouse=True)
def catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite3')


def selection(column='group', values=None):
    return CrossFilter(column=column, operator='in', values=values or ['A'])


def describe(identifier, filters=None):
    return sql_analysis.run(identifier, AnalysisConfig(method='descriptive', features=['x']), filters)


def test_descriptive_small_distinct_counts_are_exact_and_exclude_nulls():
    source='SELECT CASE WHEN i<400 THEN i::DOUBLE END AS x, CASE WHEN i<400 THEN (i%3)::VARCHAR END AS category FROM range(402) r(i)'
    profile={'rows':402,'columns':[{'name':'x','dtype':'DOUBLE','numeric':True},{'name':'category','dtype':'VARCHAR','numeric':False}]}
    result=sql_analysis._execute('unused',AnalysisConfig(method='descriptive',features=['x','category']),source_override=source,profile_override=profile)
    rows={row['column']:row for row in result['tables'][0]['rows']}
    assert rows['x']['unique']==400
    assert rows['category']['unique']==3
    assert all(row['count']==400 and row['missing']==2 for row in rows.values())
    assert result['approximate_unique'] is False
    assert any('Distinct counts are exact.' in note for note in result['notes'])


def test_descriptive_large_distinct_estimates_are_bounded_by_valid_count():
    source="SELECT CASE WHEN i<400 THEN i::DOUBLE WHEN i=400 THEN 'Infinity'::DOUBLE END AS x, NULL::DOUBLE AS empty FROM range(100001) r(i)"
    profile={'rows':100001,'columns':[{'name':name,'dtype':'DOUBLE','numeric':True} for name in ['x','empty']]}
    result=sql_analysis._execute('unused',AnalysisConfig(method='descriptive',features=['x','empty']),source_override=source,profile_override=profile)
    rows={row['column']:row for row in result['tables'][0]['rows']}
    assert rows['x']['count']==400
    assert rows['x']['missing']==99601
    assert 0<rows['x']['unique']<=400
    assert rows['empty']['unique']==rows['empty']['count']==0
    assert result['approximate_unique'] is True
    assert any('Distinct counts are approximate.' in note for note in result['notes'])


def test_descriptive_scope_missing_values_and_provenance(monkeypatch):
    source = storage.save('scope', pd.DataFrame({'x': [1., 3., None, 100.], 'group': ['A', 'A', 'A', 'B']}))
    monkeypatch.setattr(storage, 'load', lambda *_: pytest.fail('No full dataframe load'))
    monkeypatch.setattr(storage, 'metadata_profile', lambda *_: pytest.fail('Descriptive analysis needs only dataset dimensions'))
    read_definition = storage.definition
    definition_reads = []

    def count_definition(identifier):
        definition_reads.append(identifier)
        return read_definition(identifier)

    monkeypatch.setattr(storage, 'definition', count_definition)
    full = describe(source['id'])
    assert len(definition_reads) <= 2  # One for the source and one shared by both receipts.
    value = describe(source['id'], [selection()])
    row = value['tables'][0]['rows'][0]
    assert (row['count'], row['mean'], row['50%'], row['missing']) == (2, 2, 2, 1)
    assert row['std'] == pytest.approx(2 ** .5)
    assert value['source_rows'] == value['used_rows'] == value['population_rows'] == 3
    assert value['dropped_rows'] == 0
    assert value['dataset_id'] == source['id']
    assert value['parameters'] == full['parameters']
    assert full['source_rows'] == 4
    assert full['tables'][0]['rows'][0]['mean'] == pytest.approx(104 / 3)
    definition = storage.definition(source['id'])
    assert value['provenance']['definition_sha256'] == hashlib.sha256(json.dumps(definition, sort_keys=True, default=str).encode()).hexdigest()
    assert value['provenance']['physical_version_id'] == source['id']
    assert value['basis']['input_token'] == full['basis']['input_token'] == digest({'version': source['id'], 'definition': definition})
    assert value['provenance']['scope'] == {'filters': [selection().model_dump()], 'dataset_rows': 4, 'population_rows': 3}


def test_descriptive_rows_follow_source_schema_order_for_sql_and_frame_paths():
    frame = pd.DataFrame({
        'z_measure': [1., 2., 3.],
        'category': ['B', 'A', 'B'],
        'event_time': pd.date_range('2026-01-01', periods=3),
        'a_measure': [4., 5., 6.],
    })
    source = storage.save('descriptive order', frame)
    # This mirrors a prior manual selection followed by Select All: selected
    # order differs from source order, but the final result should use schema order.
    request = AnalysisConfig(method='descriptive', features=['a_measure', 'event_time', 'z_measure', 'category'])
    expected = list(frame.columns)
    for result in (sql_analysis.run(source['id'], request), run_frame(frame, request)):
        assert result['parameters']['features'] == expected
        assert [row['column'] for row in result['tables'][0]['rows']] == expected
    # A non-exhaustive manual selection follows source-relative order as well.
    subset = AnalysisConfig(method='descriptive', features=['a_measure', 'category'])
    result = sql_analysis.run(source['id'], subset)
    assert result['parameters']['features'] == ['category', 'a_measure']
    assert [row['column'] for row in result['tables'][0]['rows']] == ['category', 'a_measure']
    # The canonicalization is descriptive-only; independent numeric analyses
    # retain their explicit request order.
    independent = AnalysisConfig(method='normality', features=['a_measure', 'z_measure'])
    for result in (sql_analysis.run(source['id'], independent), run_frame(frame, independent)):
        assert [entry['column'] for entry in result['column_results']] == ['a_measure', 'z_measure']


def test_descriptive_unknown_feature_is_preserved_for_normal_validation():
    source = storage.save('descriptive missing', pd.DataFrame({'z': [1, 2], 'a': ['x', 'y']}))
    request = AnalysisConfig(method='descriptive', features=['missing', 'a', 'z'])
    with pytest.raises(HTTPException) as error:
        sql_analysis.run(source['id'], request)
    assert error.value.status_code == 422


def test_regression_filters_before_training_and_counts_missing():
    source = storage.save('regression', pd.DataFrame({
        'x': list(range(1, 13)) + [None] + list(range(1, 13)),
        'y': [2 * x + 7 for x in range(1, 13)] + [9] + [-8 * x for x in range(1, 13)],
        'group': ['A'] * 13 + ['B'] * 12,
    }))
    value = sql_analysis.run(source['id'], AnalysisConfig(method='regression', features=['x'], target='y'), [selection()])
    coefficients = {row['feature']: row['coefficient'] for row in value['tables'][0]['rows']}
    assert coefficients == pytest.approx({'절편': 7, 'x': 2})
    assert (value['source_rows'], value['used_rows'], value['dropped_rows']) == (13, 12, 1)
    assert value['metrics'][0]['value'] == pytest.approx(1)


def test_sampling_selects_only_filtered_population():
    source = storage.save('sample', pd.DataFrame({'x': list(range(10)) + [1000] * 100, 'group': ['A'] * 10 + ['B'] * 100}))
    config = AnalysisConfig(method='descriptive', features=['x'], execution_mode='sample', sample_size=5)
    value = sql_analysis.run(source['id'], config, [selection()])
    assert value['sampled'] is True
    assert value['sample_rows'] == value['used_rows'] == 5
    assert value['source_rows'] == value['population_rows'] == 10
    assert value['tables'][0]['rows'][0]['max'] <= 9
    assert value['tables'] == sql_analysis.run(source['id'], config, [selection()])['tables']


def test_null_category_and_temporal_range_have_table_semantics():
    source = storage.save('dates', pd.DataFrame({'x': [1, 3, 100], 'group': [None, None, '(결측)'], 'day': pd.date_range('2026-01-01', periods=3)}))
    filters = [selection(values=[None]), CrossFilter(column='day', operator='range', lower=pd.Timestamp('2026-01-02').timestamp() * 1000, upper=pd.Timestamp('2026-01-03').timestamp() * 1000, upper_inclusive=False)]
    value = describe(source['id'], filters)
    assert value['source_rows'] == 1
    assert value['tables'][0]['rows'][0]['mean'] == 3


@pytest.mark.parametrize('condition', [
    {'column': 'missing', 'operator': 'in', 'values': ['A']},
    {'column': 'group', 'operator': 'range', 'lower': 1},
    {'column': 'x', 'operator': 'sql', 'values': ['A']},
    {'column': 'x', 'operator': 'range', 'lower': float('inf')},
])
def test_invalid_filters_are_rejected(condition):
    source = storage.save('invalid', pd.DataFrame({'x': [1, 2], 'group': ['A', 'B']}))
    with pytest.raises(HTTPException) as error:
        describe(source['id'], [condition])
    assert error.value.status_code == 422


def test_empty_scope_and_filtered_model_persistence_are_explicit(monkeypatch):
    source = storage.save('empty', pd.DataFrame({'x': [1, 2], 'group': ['A', 'B']}))
    filters = [selection(values=['absent'])]
    value = describe(source['id'], filters)
    assert value['source_rows'] == value['population_rows'] == 0
    assert value['tables'][0]['rows'][0]['count'] == 0
    assert value['tables'][0]['rows'][0]['mean'] is None
    for config in [AnalysisConfig(method='pca', features=['x']), AnalysisConfig(method='descriptive', features=['x'], execution_mode='sample')]:
        with pytest.raises(HTTPException, match='필터 범위') as error:
            sql_analysis.run(source['id'], config, filters)
        assert error.value.status_code == 422
    from app import models
    monkeypatch.setattr(models, 'train', lambda *_: pytest.fail('Must not train an unfiltered model'))
    with pytest.raises(HTTPException, match='persist_model') as error:
        sql_analysis.run(source['id'], AnalysisConfig(method='pca', features=['x'], persist_model=True), [selection()])
    assert error.value.status_code == 422


def test_join_and_pivot_scopes_apply_to_virtual_output():
    left = storage.save('left', pd.DataFrame({'key': [1, 2, 3], 'x': [10, 20, 30]}))
    right = storage.save('right', pd.DataFrame({'key': [1, 2, 3], 'group': ['A', 'B', 'A']}))
    joined = relational.create_join(JoinSpec(left_id=left['id'], right_id=right['id'], keys=[{'left': 'key', 'right': 'key'}]))
    value = describe(joined['id'], [selection()])
    assert value['source_rows'] == 2
    assert value['tables'][0]['rows'][0]['mean'] == 20
    pivot = relational.create_pivot(joined['id'], PivotSpec(rows=['group'], column='key', value='x', values=['1', '2', '3']))
    value = sql_analysis.run(pivot['id'], AnalysisConfig(method='descriptive', features=['1']), [selection()])
    assert value['source_rows'] == 1
    assert value['tables'][0]['rows'][0]['mean'] == 10


def test_small_filtered_scope_uses_bounded_exact_path_for_large_dataset():
    source = storage.save('large', pd.DataFrame({'x': range(100_001), 'group': ['A'] * 10 + ['B'] * 99_991}))
    config = AnalysisConfig(method='ecdf', features=['x'])
    value = sql_analysis.run(source['id'], config, [selection()])
    assert value['source_rows'] == value['used_rows'] == 10
    assert value['sampled'] is False
    assert value['distribution_diagnostic']['display_mode']=='exact'
    assert sum(point['count'] for point in value['plot']['data'])==10
    full=sql_analysis.run(source['id'], config.model_copy(update={'execution_mode':'exact'}))
    assert full['source_rows']==full['used_rows']==100_001 and not full['sampled']
    assert full['automatic_selection']['strategy']=='full'
    assert full['distribution_diagnostic']['display_mode']=='binned'
    assert len(full['plot']['data'])<=62 and full['plot']['data'][-1]['value']==1
    assert sum(point['count'] for point in full['plot']['data'])==100_001
