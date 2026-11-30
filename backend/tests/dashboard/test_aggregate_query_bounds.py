"""Complete grouped reductions avoid shipping their category keys back to SQL."""
from decimal import Decimal

import duckdb
import pytest

from app.charts import ChartConfig
from app.features.visualization.numeric_aggregates import collect
from app.features.visualization.source import Source


class RecordedConnection:
    def __init__(self, connection):
        self.connection = connection
        self.queries = []

    def execute(self, query):
        self.queries.append(query)
        return self.connection.execute(query)


@pytest.mark.parametrize('aggregation,expected', [
    ('sum', Decimal(6)), ('mean', Decimal(3)), ('count', Decimal(2)),
    ('min', Decimal(2)), ('max', Decimal(4)), ('median', Decimal(3)),
])
def test_complete_group_reductions_have_no_key_join(aggregation, expected):
    with duckdb.connect() as connection:
        connection.execute("CREATE TABLE observations(g VARCHAR,h VARCHAR,v DOUBLE)")
        # Native NULL, quote escaping, and long labels exercise the same key
        # identities previously serialized into a VALUES table for every pass.
        labels = [None, "a'quoted", 'z' * 20000]
        connection.executemany('INSERT INTO observations VALUES (?,?,?)', [
            (label, h, value)
            for label in labels for h in ['one', 'two'] for value in [2., 4., None]
        ])
        recorded = RecordedConnection(connection)
        config = ChartConfig(kind='grouped', x='g', group='h', y='v', aggregation=aggregation)
        source = Source(recorded, 'SELECT * FROM observations',
                        {'g': 'VARCHAR', 'h': 'VARCHAR', 'v': 'DOUBLE'}, config)
        rows, receipt = collect(source, [('x', source.x()), ('group', 'h')],
                                [('value', 'v', aggregation)], 6)
        assert len(rows) == 6
        assert all(row['_values']['value']['value'] == expected for row in rows)
        assert [(row['x'], row['group']) for row in rows] == [
            (label, h) for label in ["a'quoted", 'z' * 20000, None] for h in ['one', 'two']
        ]
        assert receipt['source_rows'] == 18
        assert receipt['contributing_rows'] == 12
        assert receipt['omitted_groups'] == 0
        assert all(' AS s(' not in query for query in recorded.queries)
        # This verifies the optimization at the actual engine-plan boundary.
        for query in recorded.queries[1:]:
            plan = connection.execute('EXPLAIN ' + query).fetchone()[1]
            assert 'HASH_JOIN' not in plan


def test_partial_group_reduction_still_filters_omitted_keys_and_counts_mass():
    with duckdb.connect() as connection:
        connection.execute("CREATE TABLE observations AS SELECT * FROM (VALUES ('a',2.),('b',4.),('c',100.)) t(g,v)")
        recorded = RecordedConnection(connection)
        config = ChartConfig(kind='bar', x='g', y='v')
        source = Source(recorded, 'SELECT * FROM observations', {'g': 'VARCHAR', 'v': 'DOUBLE'}, config)
        rows, receipt = collect(source, [('label', source.x())], [('value', 'v', 'sum')],
                                2, partial=True)
        assert [row['label'] for row in rows] == ['a', 'b']
        assert [row['_values']['value']['value'] for row in rows] == [Decimal(2), Decimal(4)]
        assert receipt['full_groups'] == 3
        assert receipt['displayed_value'] == 6
        assert receipt['full_value'] == 106
        assert receipt['omitted_value'] == 100
        selected_queries = [query for query in recorded.queries if ' AS s(' in query]
        assert selected_queries
        assert all('HASH_JOIN' in connection.execute('EXPLAIN ' + query).fetchone()[1]
                   for query in selected_queries)
