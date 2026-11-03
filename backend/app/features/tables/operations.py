"""Validated table-view operations, applied before projection and viewport slicing."""
import math
from decimal import Decimal, InvalidOperation
from fastapi import HTTPException
from ... import engine


def validate(spec, columns):
    for column in [v.column for v in spec.table_filters] + ([spec.sort.column] if spec.sort else []):
        if column not in columns:
            raise HTTPException(422, 'Unknown table filter or sort column.')


def operand(condition, dtype):
    if condition.operator in {'eq', 'neq', 'gt', 'lt'} and engine.numeric(dtype):
        try:
            if any(part in dtype.upper() for part in ('FLOAT', 'DOUBLE', 'REAL')):
                value = float(condition.value)
                if not math.isfinite(value): raise ValueError()
            else:
                value = Decimal(condition.value)
                if not value.is_finite() or len(value.as_tuple().digits) > 38 or abs(value.as_tuple().exponent) > 38: raise ValueError()
            return value
        except (ValueError, InvalidOperation):
            raise HTTPException(422, 'A finite numeric filter value is required.')
    return condition.value


def ordering(spec, columns):
    # Full-row tie breakers keep independently fetched column windows aligned.
    if not spec.sort: return list(columns), [False] * len(columns)
    names = [spec.sort.column] + [c for c in columns if c != spec.sort.column]
    return names, [spec.sort.direction == 'desc'] + [False] * (len(names) - 1)


def sql_where(spec, columns):
    validate(spec, columns)
    clauses = [engine.where(spec.filters, columns)]
    for condition in spec.table_filters:
        col = engine.ident(condition.column)
        value = operand(condition, columns[condition.column])
        text = f'CAST({col} AS VARCHAR)'
        if condition.operator == 'is_null': clause = f'{col} IS NULL'
        elif condition.operator == 'not_null': clause = f'{col} IS NOT NULL'
        elif condition.operator == 'contains': clause = f'contains(lower({text}), lower({engine.literal(value)}))'
        else:
            comparison = {'eq': '=', 'neq': '<>', 'gt': '>', 'lt': '<'}[condition.operator]
            left = f'TRY_CAST({col} AS DOUBLE)' if isinstance(value, float) else col if isinstance(value, Decimal) else text
            literal = str(value) if isinstance(value, Decimal) else engine.literal(value)
            clause = f'{left} {comparison} {literal}'
        clauses.append(clause)
    return ' AND '.join(f'({clause})' for clause in clauses)


def polars_filter(frame, spec, columns):
    from ... import polars_engine as p
    validate(spec, columns)
    frame = p.apply_filters(frame, spec.filters, columns)
    for condition in spec.table_filters:
        col = p.pl.col(condition.column)
        value = operand(condition, columns[condition.column])
        text = col.cast(p.pl.String, strict=False)
        if condition.operator == 'is_null': predicate = col.is_null()
        elif condition.operator == 'not_null': predicate = col.is_not_null()
        elif condition.operator == 'contains': predicate = text.str.to_lowercase().str.contains(value.lower(), literal=True)
        else:
            left = col.cast(p.pl.Float64, strict=False) if isinstance(value, float) else col if isinstance(value, Decimal) else text
            predicate = {'eq': lambda: left == value, 'neq': lambda: left != value, 'gt': lambda: left > value, 'lt': lambda: left < value}[condition.operator]()
        frame = frame.filter(predicate)
    return frame
