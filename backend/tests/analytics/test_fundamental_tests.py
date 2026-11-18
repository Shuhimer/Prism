"""Reference and whole-source count contracts for elementary inference."""
from decimal import Decimal
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from pydantic import BaseModel, Field
from scipy import stats
from statsmodels.stats.descriptivestats import sign_test
from statsmodels.stats.multitest import multipletests

from app.features.analytics import fundamental_tests as module
from app.features.analytics.fundamental_tests.settings import GofExpected, token_key
from app.features.analytics.mcnemar import category_token


class Request(BaseModel):
    method: str
    features: list[str] = ['x']
    execution_mode: str = 'exact'
    positive_category: str = ''
    null_proportion: float = .5
    null_median: float = 0.
    test_alternative: str = 'two-sided'
    gof_expected: list[Any] = []
    gof_p_method: str = 'auto'
    gof_resamples: int = 9999
    gof_seed: int = 42
    confidence_level: float = .95
    persist_model: bool = False
    tuning: Any = Field(default_factory=lambda: type('Tuning', (), {'enabled': False})())


def request(method='binomial_test', **kwargs):
    return Request(method=method, **kwargs)


def summary(result):return result['tables'][0]['rows'][0]


def sql(frame, req):
    with duckdb.connect() as con:
        con.register('input_frame', frame)
        cols = con.execute('DESCRIBE SELECT * FROM input_frame').fetchall()
        return module.run_sql(con, 'SELECT * FROM input_frame', req, {'columns': {row[0]: {'dtype': row[1]} for row in cols}})


@pytest.mark.parametrize('alternative', ['two-sided', 'less', 'greater'])
@pytest.mark.parametrize('successes', [0, 3, 10])
def test_binomial_scipy_exact_zero_all_and_direction(successes, alternative):
    frame = pd.DataFrame({'x': ['yes'] * successes + ['no'] * (10-successes) + [None]})
    req = request(positive_category=category_token('yes'), null_proportion=.3, test_alternative=alternative)
    result = module.run_frame(frame, req)
    expected = stats.binomtest(successes, 10, p=.3, alternative=alternative)
    row = summary(result)
    assert row['p_value'] == pytest.approx(expected.pvalue)
    assert (row['ci_low'], row['ci_high']) == pytest.approx(expected.proportion_ci(method='exact'))
    assert result['used_rows'] == 10 and result['dropped_rows'] == 1
    assert sql(frame, req)['tables'] == result['tables']


@pytest.mark.parametrize('null', [0., 1.])
def test_binomial_boundary_null(null):
    out = module.run_frame(pd.DataFrame({'x': [True, False]}), request(positive_category=category_token(True), null_proportion=null))
    assert summary(out)['p_value'] == 0


def test_sign_ties_missing_and_statsmodels_reference():
    frame = pd.DataFrame({'x': [-3., -2., 0., 0., 1., 3., 4., np.nan, np.inf]})
    req = request('sign_test')
    out = module.run_frame(frame, req)
    row = summary(out)
    assert row['p_value'] == pytest.approx(sign_test(np.array([-3., -2., 0., 0., 1., 3., 4.]), 0)[1])
    assert (row['below'], row['ties'], row['above'], row['effective_N']) == (2, 2, 3, 5)
    assert out['used_rows'] == 7 and out['dropped_rows'] == 2
    assert sql(frame, req)['tables'] == out['tables']
    with pytest.raises(HTTPException):module.run_frame(pd.DataFrame({'x': [0., 0., np.nan]}), req)


def test_sign_multiple_requested_family_holm_and_failure():
    frame = pd.DataFrame({'a': [1.] * 8, 'b': [-1.] * 3 + [1.] * 5, 'c': [0.] * 8})
    req = request('sign_test', features=['a', 'b', 'c'])
    out = module.run_frame(frame, req)
    assert out['row_accounting'] == 'per_column'
    assert out['column_results'][2]['status'] == 'failed'
    children = [entry['result'] for entry in out['column_results'][:2]]
    raw = [summary(child)['p_value'] for child in children]
    expected = multipletests(raw + [1.], method='holm')[1][:2]
    adjusted = [next(m['value'] for m in child['metrics'] if m['label'] == 'p-value (Holm)') for child in children]
    assert adjusted == pytest.approx(expected)
    assert sql(frame, req)['tables'] == out['tables']


def expected(**probabilities):return [{'category_token': category_token(k), 'probability': v} for k, v in probabilities.items()]


def test_gof_complete_support_zero_observed_scipy_reference():
    frame = pd.DataFrame({'x': ['a'] * 20 + ['b'] * 10 + [None]})
    req = request('chi_square_gof', gof_expected=expected(a=.5, b=.25, c=.25))
    out = module.run_frame(frame, req)
    row = summary(out)
    reference = stats.chisquare([20, 10, 0], [15, 7.5, 7.5])
    assert row['chi_square'] == pytest.approx(reference.statistic)
    assert row['p_value'] == pytest.approx(reference.pvalue)
    assert row['df'] == 2
    cells = out['tables'][1]['rows']
    assert cells[-1]['category'] == 'c' and cells[-1]['observed'] == 0 and cells[-1]['expected'] == 7.5
    assert sql(frame, req)['tables'] == out['tables']


def test_gof_sparse_retains_descriptives_withholds_pvalue():
    out = module.run_frame(pd.DataFrame({'x': ['a', 'a', 'b']}), request('chi_square_gof', gof_expected=expected(a=.5, b=.5), gof_p_method='asymptotic'))
    assert summary(out)['p_value'] is None
    assert summary(out)['p_status'] == 'unavailable_sparse_expected_counts'
    assert out['warnings'] and len(out['tables'][1]['rows']) == 2


@pytest.mark.parametrize('entries', [[], expected(a=.4, b=.4), expected(a=0., b=1.), expected(a=float('nan'), b=.5), expected(a=.5, b=.5) + expected(a=.1)])
def test_gof_invalid_probabilities_rejected(entries):
    with pytest.raises(HTTPException):module.run_frame(pd.DataFrame({'x': ['a', 'b']}), request('chi_square_gof', gof_expected=entries))


def test_gof_observed_outside_support_and_type_identity():
    with pytest.raises(HTTPException):module.run_frame(pd.DataFrame({'x': ['a', 'c']}), request('chi_square_gof', gof_expected=expected(a=.5, b=.5)))
    with pytest.raises(HTTPException):module.run_frame(pd.DataFrame({'x': [1, 2]}), request(positive_category=category_token('1')))
    assert len({category_token(1), category_token('1'), category_token(True)}) == 3
    for bad in ['["number","1.0"]', '["number","NaN"]', '["number","1e999999999"]', '["boolean","True"]', '["text","a"]']:
        with pytest.raises(HTTPException):token_key(bad)


def test_native_hugeint_categories_and_exact_sign_comparisons():
    with duckdb.connect() as con:
        source = 'SELECT * FROM (VALUES (9007199254740992::HUGEINT), (9007199254740993::HUGEINT), (NULL::HUGEINT)) t(x)'
        profile = {'columns': {'x': {'dtype': 'HUGEINT'}}}
        req = request(positive_category=category_token(Decimal('9007199254740993')))
        out = module.run_sql(con, source, req, profile)
        assert summary(out)['successes'] == 1 and out['used_rows'] == 2
        req = request('sign_test', null_median=9007199254740992.)
        row = summary(module.run_sql(con, source, req, profile))
        assert (row['ties'], row['above']) == (1, 1)


@pytest.mark.parametrize('method', ['binomial_test', 'chi_square_gof'])
def test_preflight_discovers_typed_levels_with_unset_settings(method):
    with duckdb.connect() as con:
        result = module.preflight(con, "SELECT * FROM (VALUES ('a'), ('b')) t(x)", request(method), {'columns': {'x': {'dtype': 'VARCHAR'}}})
    assert not result['valid'] and result['errors']
    assert [row['token'] for row in result['category_levels']] == [category_token('a'), category_token('b')]


def test_count_only_sql_large_source_and_category_cap():
    with duckdb.connect() as con:
        profile = {'columns': {'x': {'dtype': 'BIGINT'}}}
        out = module.run_sql(con, 'SELECT i%2 AS x FROM range(100000000) t(i)', request(positive_category=category_token(1)), profile)
        assert out['used_rows'] == 100000000 and summary(out)['successes'] == 50000000
        assert out['plot'] is None
        with pytest.raises(HTTPException):module.run_sql(con, 'SELECT i AS x FROM range(21) t(i)', request('chi_square_gof', gof_expected=expected(a=.5, b=.5)), profile)


def test_gof_monte_carlo_reproducible_reference_and_auto_sparse():
    frame = pd.DataFrame({'x': ['a', 'a', 'a']})
    req = request('chi_square_gof', gof_expected=expected(a=.5, b=.5), gof_resamples=999, gof_seed=13)
    out = module.run_frame(frame, req)
    draws = np.random.default_rng(13).multinomial(3, [.5, .5], size=999)
    statistics = ((draws - 1.5)**2/1.5).sum(axis=1)
    target = summary(out)['chi_square']
    count = int(np.count_nonzero(statistics >= target - 64*np.finfo(float).eps*max(1., target)))
    assert summary(out)['p_value'] == (count+1)/1000
    assert out['gof_test']['actual_p_method'] == 'monte_carlo'
    assert out['gof_test']['p_resolution'] == .001
    assert out['gof_test']['monte_carlo_standard_error'] > 0
    assert sql(frame, req)['tables'] == out['tables']
    assert module.run_frame(frame, req)['gof_test'] == out['gof_test']


@pytest.mark.parametrize('method', ['binomial_test', 'sign_test', 'chi_square_gof'])
def test_real_config_dispatch_and_safe_aggregate_evidence(method):
    from app.analysis import AnalysisConfig, run
    from app.features.analytics.approved_evidence import existing_tables, public_method_table
    kwargs = {'positive_category': category_token(1)} if method == 'binomial_test' else {'gof_expected': [{'category_token': category_token(value), 'probability': .5} for value in [0, 1]]} if method == 'chi_square_gof' else {}
    config = AnalysisConfig(method=method, features=['x'], **kwargs)
    result = run(pd.DataFrame({'x': [0, 1, 1, 0, 1]}), config)
    tables, receipt = existing_tables(result)
    assert tables and receipt['omitted_tables'] == 0
    assert tables[0]['rows'][0]['p_value'] == summary(result)['p_value']
    if method == 'chi_square_gof':
        assert tables[0]['rows'][0]['actual_p_method'] == 'monte_carlo'
        assert 'monte_carlo_standard_error' in tables[0]['rows'][0]
        assert tables[1]['rows'][0]['category_token'] == category_token(0)
    else:
        assert 'ci_low' in tables[0]['rows'][0] and 'ci_high' in tables[0]['rows'][0]
    assert public_method_table(result, 0)['rows'] == tables[0]['rows']
    # Arbitrary source rows cannot be injected into this explicit aggregate allowlist.
    result['tables'][0]['columns'].append('unapproved_source_value')
    result['tables'][0]['rows'][0]['unapproved_source_value'] = 'private'
    assert 'unapproved_source_value' not in existing_tables(result)[0][0]['columns']
    assert 'unapproved_source_value' not in public_method_table(result, 0)['rows'][0]


def test_gof_expected_category_kind_must_match_native_column():
    config = request('chi_square_gof', gof_expected=[{'category_token': category_token('a'), 'probability': .5}, {'category_token': category_token(1), 'probability': .5}])
    with pytest.raises(HTTPException):module.run_frame(pd.DataFrame({'x': ['a']}), config)


def test_integer_null_median_retains_native_identity_through_real_config():
    from app.analysis import AnalysisConfig, run
    from pydantic import ValidationError
    reference = 9007199254740993
    config = AnalysisConfig(method='sign_test', features=['x'], null_median=reference)
    assert type(config.null_median) is int and config.null_median == reference
    frame = pd.DataFrame({'x': pd.Series([reference-1, reference, reference+1], dtype='int64')})
    row = summary(run(frame, config))
    assert (row['below'], row['ties'], row['above']) == (1, 1, 1)
    assert summary(sql(frame, config)) == row
    with pytest.raises(ValidationError):AnalysisConfig(method='sign_test', features=['x'], null_median=2**128)
    with pytest.raises(ValidationError):AnalysisConfig(method='sign_test', features=['x'], null_median=True)
    with pytest.raises(ValidationError):AnalysisConfig(method='sign_test', features=['x'], null_median=float('inf'))


def test_unsigned_128bit_integer_null_median_uses_native_sql_literal():
    from app.analysis import AnalysisConfig
    reference = 2**127+1
    config = AnalysisConfig(method='sign_test', features=['x'], null_median=reference)
    source = f"SELECT * FROM (VALUES ('{reference-1}'::UHUGEINT), ('{reference}'::UHUGEINT), ('{reference+1}'::UHUGEINT)) t(x)"
    with duckdb.connect() as con:
        row = summary(module.run_sql(con, source, config, {'columns': {'x': {'dtype': 'UHUGEINT'}}}))
    assert (row['below'], row['ties'], row['above']) == (1, 1, 1)


@pytest.mark.parametrize('reference', [9007199254740993, 9007199254740995, .1])
def test_float_source_reference_comparison_does_not_create_false_integer_ties(reference):
    from app.analysis import AnalysisConfig
    values = [float(reference), np.nextafter(float(reference), -np.inf), np.nextafter(float(reference), np.inf)]
    frame = pd.DataFrame({'x': values})
    config = AnalysisConfig(method='sign_test', features=['x'], null_median=reference)
    row = summary(module.run_frame(frame, config))
    assert summary(sql(frame, config)) == row
    if isinstance(reference, int):assert row['ties'] == 0
    else:assert row['ties'] == 1


@pytest.mark.parametrize('method', ['binomial_test', 'chi_square_gof'])
def test_preflight_reuses_discovered_category_count_query(method):
    class Spy:
        def __init__(self, connection):self.connection, self.queries = connection, []
        def execute(self, query):
            self.queries.append(query)
            return self.connection.execute(query)
    kwargs = {'positive_category': category_token('a')} if method == 'binomial_test' else {'gof_expected': expected(a=.5, b=.5)}
    with duckdb.connect() as connection:
        spy = Spy(connection)
        result = module.preflight(spy, "SELECT * FROM (VALUES ('a'), ('b')) t(x)", request(method, **kwargs), {'columns': {'x': {'dtype': 'VARCHAR'}}})
    assert result['valid']
    assert len([query for query in spy.queries if 'GROUP BY' in query]) == 1
    assert len(spy.queries) == 2


@pytest.mark.parametrize('dtype,reference,value,expected_counts', [
    ('UHUGEINT', 9007199254740993, 9007199254740992, (1, 0, 0)),
    ('HUGEINT', 2**127+1, 2**127-1, (1, 0, 0)),
    ('UHUGEINT', -1, 0, (0, 0, 1)),
    ('UHUGEINT', 9007199254740992., 9007199254740993, (0, 0, 1)),
])
def test_integer_center_avoids_signed_unsigned_sql_promotion(dtype, reference, value, expected_counts):
    from app.analysis import AnalysisConfig
    config = AnalysisConfig(method='sign_test', features=['x'], null_median=reference)
    with duckdb.connect() as connection:
        row = summary(module.run_sql(connection, f"SELECT '{value}'::{dtype} AS x", config, {'columns': {'x': {'dtype': dtype}}}))
    assert (row['below'], row['ties'], row['above']) == expected_counts


@pytest.mark.parametrize('reference,values,expected_counts', [
    (16777217, [16777216, 16777218], (1, 0, 1)),
    (.1, [np.nextafter(np.float32(.1), np.float32(-np.inf)), np.float32(.1)], (1, 0, 1)),
    (float(np.float32(.1)), [np.nextafter(np.float32(.1), np.float32(-np.inf)), np.float32(.1), np.nextafter(np.float32(.1), np.float32(np.inf))], (1, 1, 1)),
])
def test_float32_native_sql_and_frame_reference_parity(reference, values, expected_counts):
    from app.analysis import AnalysisConfig
    frame = pd.DataFrame({'x': np.asarray(values, dtype=np.float32)})
    config = AnalysisConfig(method='sign_test', features=['x'], null_median=reference)
    row = summary(module.run_frame(frame, config))
    assert (row['below'], row['ties'], row['above']) == expected_counts
    assert summary(sql(frame, config)) == row
