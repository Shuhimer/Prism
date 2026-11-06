"""Typed reusable aggregate expressions; identifiers only, no executable formulas."""
from contextvars import ContextVar
from contextlib import contextmanager
from ... import engine
ACTIVE=ContextVar('metric_expression',default=None)


@contextmanager
def bind(value):
    token=ACTIVE.set(value)
    try:yield
    finally:ACTIVE.reset(token)


def sql(column,default):
    value=ACTIVE.get()
    if not value or column!=value['measure'] or value.get('calculation','aggregate')=='aggregate':return default
    numerator=engine.ident(value['measure'])
    if value['calculation']=='distinct_count':return f'count(DISTINCT {numerator})'
    denominator=engine.ident(value['denominator'])
    def aggregate(name,kind):
        return f'count({name})' if kind=='count' else f'sum(CASE WHEN isfinite(TRY_CAST({name} AS DOUBLE)) THEN TRY_CAST({name} AS DOUBLE) END)'
    return f"({aggregate(numerator,value['aggregation'])}*1.0/nullif({aggregate(denominator,value['denominator_aggregation'])},0))"
