"""Validated table-view operations, applied before projection and viewport slicing."""
import math
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from fastapi import HTTPException
from ... import engine
from .models import table_sorts


def validate(spec, columns):
    for column in [v.column for v in spec.table_filters] + [item.column for item in table_sorts(spec)]:
        if column not in columns:
            raise HTTPException(422, 'Unknown table filter or sort column.')


def operand(condition, dtype):
    if condition.operator in {'eq', 'neq', 'gt', 'gte', 'lt', 'lte'}:
        try:
            if 'TIMESTAMP' in dtype.upper() or 'DATETIME' in dtype.upper():
                return datetime.fromisoformat(condition.value.replace('Z', '+00:00'))
            if dtype.upper() == 'DATE': return date.fromisoformat(condition.value)
            if 'BOOL' in dtype.upper():
                if condition.value.lower() not in {'true', 'false'}: raise ValueError()
                return condition.value.lower() == 'true'
        except ValueError:
            raise HTTPException(422, 'A valid date, datetime or boolean filter value is required.')
    if condition.operator in {'eq', 'neq', 'gt', 'gte', 'lt', 'lte'} and engine.numeric(dtype):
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



def membership(condition,dtype):
    return [operand(condition.model_copy(update={'operator':'eq','value':value}),dtype) for value in condition.values]


def typed_column(col,value,text):
    return f'TRY_CAST({col} AS DOUBLE)' if isinstance(value,float) else col if isinstance(value,(Decimal,date,bool)) else text

def ordering(spec, columns):
    # Full-row tie breakers keep independently fetched column windows aligned.
    items = table_sorts(spec)
    names = [item.column for item in items]
    rest = [c for c in columns if c not in names]
    return names + rest, [item.direction == 'desc' for item in items] + [False] * len(rest)


def sql_where(spec, columns):
    validate(spec, columns)
    clauses = [engine.where(spec.filters, columns)]
    for condition in spec.table_filters:
        col = engine.ident(condition.column)
        value = operand(condition, columns[condition.column])
        text = f'CAST({col} AS VARCHAR)'
        if condition.operator in {'in','not_in'}:
            values=membership(condition,columns[condition.column])
            left=typed_column(col,values[0],text)
            literals=','.join(str(item) if isinstance(item,Decimal) else engine.literal(item) for item in values)
            clause=f'{left} {"NOT IN" if condition.operator=="not_in" else "IN"} ({literals})'
        elif condition.operator == 'is_null': clause = f'{col} IS NULL'
        elif condition.operator == 'not_null': clause = f'{col} IS NOT NULL'
        elif condition.operator in {'contains', 'not_contains', 'starts_with', 'ends_with'}:
            function = {'contains':'contains', 'not_contains':'contains', 'starts_with':'starts_with', 'ends_with':'ends_with'}[condition.operator]
            clause = f'{function}(lower({text}), lower({engine.literal(value)}))'
            if condition.operator == 'not_contains': clause = f'NOT ({clause})'
        else:
            comparison = {'eq': '=', 'neq': '<>', 'gt': '>', 'gte': '>=', 'lt': '<', 'lte': '<='}[condition.operator]
            left = f'TRY_CAST({col} AS DOUBLE)' if isinstance(value, float) else col if isinstance(value, (Decimal, date, bool)) else text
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
        if condition.operator in {'in','not_in'}:
            values=membership(condition,columns[condition.column])
            left=col.cast(p.pl.Float64,strict=False) if isinstance(values[0],float) else col if isinstance(values[0],(Decimal,date,bool)) else text
            predicate=p.pl.any_horizontal([left==item for item in values]) if isinstance(values[0],(Decimal,date)) else left.is_in(values)
            if condition.operator=='not_in':predicate=~predicate
        elif condition.operator == 'is_null': predicate = col.is_null()
        elif condition.operator == 'not_null': predicate = col.is_not_null()
        elif condition.operator in {'contains', 'not_contains', 'starts_with', 'ends_with'}:
            lower = text.str.to_lowercase()
            if condition.operator in {'contains', 'not_contains'}:
                predicate = lower.str.contains(value.lower(), literal=True)
                if condition.operator == 'not_contains': predicate = ~predicate
            elif condition.operator == 'starts_with': predicate = lower.str.starts_with(value.lower())
            else: predicate = lower.str.ends_with(value.lower())
        else:
            left = col.cast(p.pl.Float64, strict=False) if isinstance(value, float) else col if isinstance(value, (Decimal, date, bool)) else text
            predicate = {'eq': lambda: left == value, 'neq': lambda: left != value, 'gt': lambda: left > value, 'gte': lambda: left >= value, 'lt': lambda: left < value, 'lte': lambda: left <= value}[condition.operator]()
        frame = frame.filter(predicate)
    return frame
