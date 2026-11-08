"""Exact identity at row/preview transport boundaries, never chart arithmetic."""
from decimal import Decimal

SAFE_INTEGER = 2**53 - 1


def cell(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, int) and not isinstance(value, bool) and abs(value) > SAFE_INTEGER:
        return str(value)
    return value


def rows(values):
    return [{name: cell(value) for name, value in row.items()} for row in values]


def table_response(value):
    return {**value, 'rows': rows(value['rows'])}


def dataset_response(value):
    return {**value, 'preview': rows(value['preview'])} if 'preview' in value else value
