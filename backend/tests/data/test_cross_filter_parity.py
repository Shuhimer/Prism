"""Cross-filters and returned values have the same meaning in both engines."""

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import polars as pl
import pytest
from fastapi import HTTPException

from app import engine, polars_engine, storage
from app.query_models import CrossFilter


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite3')
    zone = ZoneInfo('America/New_York')
    frame = pl.DataFrame({
        'id': [1, 2, 3, 4, 5],
        'label': ["quoted'value", 'B', None, 'D', 'E'],
        'amount': [Decimal('0.10000000000000000001'), Decimal('0.10000000000000000002'), None, None, None],
        'score': [0.5, 1.0, None, float('inf'), float('nan')],
        'observed_at': [
            datetime(2025, 6, 1, 9, tzinfo=zone), datetime(2025, 6, 1, 10, tzinfo=zone),
            None, datetime(2025, 6, 1, 11, tzinfo=zone), None,
        ],
    }, schema_overrides={'amount': pl.Decimal(21, 20)})
    path = tmp_path / 'observations.parquet'
    frame.write_parquet(path)
    statement = f'SELECT * FROM read_parquet({engine.literal(path)})'
    with engine.session() as connection:
        columns = engine.schema(connection, statement)
    return statement, pl.scan_parquet(path), columns


@pytest.mark.parametrize('conditions, expected', [
    ([{'column': 'label', 'operator': 'in', 'values': ["quoted'value", None]}], [1, 3]),
    ([{'column': 'label', 'operator': 'in', 'values': [None]}], [3]),
    ([{'column': 'amount', 'operator': 'in', 'values': ['0.10000000000000000002', None]}], [2, 3, 4, 5]),
    ([{'column': 'observed_at', 'operator': 'in', 'values': ['2025-06-01 13:00:00+00', None]}], [1, 3, 5]),
    ([{'column': 'observed_at', 'operator': 'range', 'lower': 1748782800000,
       'upper': 1748786400000, 'upper_inclusive': False}], [1]),
    ([{'column': 'score', 'operator': 'range', 'lower': 0.5, 'upper': 1, 'upper_inclusive': False}], [1]),
    ([{'column': 'score', 'operator': 'range', 'lower': 0.5, 'upper': 1},
      {'column': 'label', 'operator': 'in', 'values': ['B', None]}], [2]),
])
def test_cross_filter_results_match(source, conditions, expected):
    statement, frame, columns = source
    filters = [CrossFilter(**condition) for condition in conditions]

    with engine.session() as connection:
        connection.execute("SET TimeZone='UTC'")
        duckdb_rows = connection.execute(
            f'SELECT id FROM ({statement}) WHERE {engine.where(filters, columns)} ORDER BY id',
        ).fetchall()
    polars_rows = polars_engine.rows(polars_engine.apply_filters(frame, filters, columns).select('id').sort('id'))
    assert [row[0] for row in duckdb_rows] == [row['id'] for row in polars_rows] == expected


@pytest.mark.parametrize('exact_decimals', [True, False])
def test_row_output_matches_for_nulls_zoned_timestamps_and_decimals(source, exact_decimals):
    statement, frame, _ = source
    with engine.session() as connection:
        connection.execute("SET TimeZone='America/Los_Angeles'")
        duckdb_rows = engine.rows(connection, f'{statement} ORDER BY id', exact_decimals=exact_decimals)
    polars_rows = polars_engine.rows(frame.sort('id'), exact_decimals=exact_decimals)

    assert duckdb_rows == polars_rows
    assert [row['amount'] for row in polars_rows] == (
        ['0.10000000000000000001', '0.10000000000000000002', None, None, None]
        if exact_decimals else [0.1, 0.1, None, None, None]
    )
    assert [row['observed_at'] for row in polars_rows] == [
        '2025-06-01T13:00:00+00:00', '2025-06-01T14:00:00+00:00',
        None, '2025-06-01T15:00:00+00:00', None,
    ]
    assert [row['score'] for row in polars_rows] == [0.5, 1.0, None, None, None]


@pytest.mark.parametrize('column, duckdb_detail, polars_detail', [
    ('unknown', '필터 열이 없습니다: unknown', '필터 열이 없습니다: unknown'),
    ('label', '범위 필터는 수치형 또는 날짜·시간 열에 적용할 수 있습니다.', '수치형 또는 날짜·시간 열의 범위가 필요합니다.'),
])
def test_cross_filter_validation_preserves_errors(source, column, duckdb_detail, polars_detail):
    _, frame, columns = source
    filters = [CrossFilter(column=column, operator='range', lower=0)]
    with pytest.raises(HTTPException) as duckdb_error:
        engine.where(filters, columns)
    with pytest.raises(HTTPException) as polars_error:
        polars_engine.apply_filters(frame, filters, columns)
    assert duckdb_error.value.status_code == polars_error.value.status_code == 422
    assert duckdb_error.value.detail == duckdb_detail
    assert polars_error.value.detail == polars_detail


def test_duckdb_range_accepts_a_legacy_iterable_of_names():
    filters = [CrossFilter(column='score', operator='range', lower=1)]
    names = iter(['score'])
    assert engine.where(filters, names) == engine.where(filters, {'score': 'DOUBLE'})
