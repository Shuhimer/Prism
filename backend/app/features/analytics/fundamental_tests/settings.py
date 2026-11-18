"""Typed settings shared by API validation and aggregate test execution."""
import json
import math
import re
from decimal import Decimal, InvalidOperation
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..mcnemar import MAX_TOKEN_BYTES, _token


class GofExpected(BaseModel):
    model_config = ConfigDict(extra='forbid')
    category_token: str = Field(min_length=1, max_length=8192)
    probability: float = Field(gt=0, le=1, allow_inf_nan=False, strict=True)

    @field_validator('category_token')
    @classmethod
    def valid_token(cls, value):
        try:
            token_key(value)
        except HTTPException as exc:
            raise ValueError(str(exc.detail)) from exc
        return value


def reject(message):
    raise HTTPException(422, message)


def token_key(token):
    try:
        if not isinstance(token, str) or len(token.encode('utf-8')) > MAX_TOKEN_BYTES:
            raise ValueError()
        value = json.loads(token)
        if not isinstance(value, list) or len(value) != 2 or not all(isinstance(x, str) for x in value):
            raise ValueError()
        kind, label = value
        if kind == 'number':
            # Reject exponent notation before Decimal formatting can expand a malicious exponent.
            if not re.fullmatch(r'-?(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?', label):raise ValueError()
            key = (kind, Decimal(label))
            if not key[1].is_finite():raise ValueError()
        elif kind == 'boolean' and label in {'true', 'false'}:key = (kind, label)
        elif kind == 'string':key = (kind, label)
        else:raise ValueError()
        if _token(key) != token:raise ValueError()
        return key
    except (ValueError, TypeError, InvalidOperation):
        reject('Use a canonical typed category token: ["string","label"], ["number","1"], or ["boolean","true"].')


def validate_median_value(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or isinstance(value, float) and not math.isfinite(value):
        raise ValueError('The null median must be a finite numeric value.')
    if isinstance(value, int) and not -(2**127) <= value < 2**128:
        raise ValueError('An integer null median must fit the native 128-bit numeric range; use a scientifically justified measurement coordinate before testing.')
    return value


def validate_settings(request):
    alternative = getattr(request, 'test_alternative', 'two-sided')
    if alternative not in {'two-sided', 'less', 'greater'}:reject('Choose two-sided, less, or greater alternative.')
    if request.method == 'binomial_test':
        p = getattr(request, 'null_proportion', .5)
        if isinstance(p, bool) or not isinstance(p, (int, float)) or not math.isfinite(p) or not 0 <= p <= 1:
            reject('The null proportion must be finite and between 0 and 1.')
        token_key(getattr(request, 'positive_category', ''))
    elif request.method == 'sign_test':
        center = getattr(request, 'null_median', 0.)
        try:validate_median_value(center)
        except ValueError as exc:reject(str(exc))
    elif request.method == 'chi_square_gof':
        method = getattr(request, 'gof_p_method', 'auto')
        if method not in {'auto', 'asymptotic', 'monte_carlo'}:reject('Choose auto, asymptotic or monte_carlo goodness-of-fit inference.')
        for field, default, lower, upper in [('gof_resamples', 9999, 199, 99999), ('gof_seed', 42, 0, 2147483647)]:
            value = getattr(request, field, default)
            if type(value) is not int or not lower <= value <= upper:reject(f'{field} must be an integer from {lower} to {upper}.')
        expected = getattr(request, 'gof_expected', [])
        if not 2 <= len(expected) <= 20:reject('Declare the complete expected support with 2–20 positive category probabilities, including zero-observed categories.')
        keys, probabilities = [], []
        for entry in expected:
            entry = entry.model_dump() if hasattr(entry, 'model_dump') else entry
            keys.append(token_key(entry['category_token']))
            p = entry['probability']
            if isinstance(p, bool) or not isinstance(p, (int, float)) or not math.isfinite(p) or not 0 < p <= 1:reject('Every expected probability must be finite and strictly positive.')
            probabilities.append(p)
        if len(set(keys)) != len(keys):reject('Expected categories must be unique typed categories.')
        if not math.isclose(math.fsum(probabilities), 1., rel_tol=0, abs_tol=1e-12):reject('Expected probabilities must sum to 1; probabilities are not automatically normalized.')
        return keys, probabilities
