"""Dataset use cases shared by HTTP handlers and durable workers.

Transport response types, queue admission and application startup stay outside
this module. Execution retains dataset authorization, version pins and basis.
"""
import numpy as np
import pandas as pd
from ... import assets, storage, imports, execution, relational, sql_analysis, exports


def list_datasets():
    return storage.list_datasets()


def get(identifier):
    return storage.get(identifier)


def check_read_access(identifier):
    # Admission only checks visibility and dependencies. The worker reads
    # the profile when it needs to plan the operation.
    assets.visible('dataset', identifier)
    storage.authorize_payload({'identifier': identifier})


def public_definition(identifier):
    definition = storage.definition(identifier)
    return {key: value for key, value in definition.items()
            if key not in {'path', 'external_files', 'object', 'objects'}}


def ingest(filename, path, remove=False):
    return imports.ingest(filename, path, remove)


def chart(identifier, config):
    return execution.chart(identifier, config)


def query(identifier, spec):
    return execution.query(identifier, spec)


def join(spec):
    return relational.create_join(spec)


def pivot(identifier, spec):
    return relational.create_pivot(identifier, spec)


def analyze(identifier, config, *, filters=None):
    return sql_analysis.run(identifier, config, filters=filters or [])


def export(identifier, format):
    return exports.export(identifier, format)


def make_demo():
    rng = np.random.default_rng(42)
    n = 240
    categories = np.array(['Analytics', 'Platform', 'Consulting', 'Support'])
    regions = np.array(['Seoul', 'Busan', 'Tokyo', 'Singapore'])
    cost = rng.normal(150, 35, n).clip(30)
    revenue = cost * rng.uniform(1.3, 2.5, n)
    frame = pd.DataFrame({'date': pd.date_range('2026-01-01', periods=n), 'category': categories[np.arange(n) % 4], 'region': regions[rng.integers(0, 4, n)], 'revenue': revenue.round(2), 'cost': cost.round(2), 'orders': rng.integers(8, 65, n), 'satisfaction': rng.normal(4.1, .45, n).clip(1, 5).round(2)})
    return storage.save('비즈니스 샘플 · 2026', frame)
