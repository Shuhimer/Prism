"""Validated data-only OLS coordinates, including safe output reconstruction."""
from decimal import Decimal, InvalidOperation, localcontext
import math

import numpy as np
from fastapi import HTTPException
from .finite_affine import dot


def parameters(fit):
    return {
        'coefficients': fit['coefficients'], 'intercept': fit['intercept'],
        'coefficient_statuses': fit['coefficient_statuses'], 'coefficient_texts': fit['coefficient_texts'],
        'intercept_status': fit['intercept_status'], 'intercept_text': fit['intercept_text'],
        'normalized_ols': {
            'anchor': fit['anchors'], 'prescale': fit['scales'],
            'coefficients': fit['normalized_coefficients'], 'intercept': fit['normalized_intercept'],
            'intercept_text': fit['normalized_intercept_text'],
            'target_anchor': fit['target_anchor'], 'target_scale': fit['target_scale'],
        },
    }


def validate(parameters, count):
    def invalid():
        raise HTTPException(409, 'Invalid portable normalized OLS coordinates.')
    state = parameters.get('normalized_ols')
    if not isinstance(state, dict):
        invalid()
    try:
        for name in ['anchor', 'prescale', 'coefficients']:
            array = np.asarray(state[name], dtype=float)
            if array.shape != (count,) or not np.isfinite(array).all():
                invalid()
            if name == 'prescale' and np.any(array <= 0):
                invalid()
        for name in ['intercept', 'target_anchor', 'target_scale']:
            if type(state[name]) not in (int, float) or not math.isfinite(state[name]):
                invalid()
        if state['target_scale'] <= 0:
            invalid()
        text = state.get('intercept_text', str(state['intercept']))
        if not isinstance(text, str) or len(text) > 200:
            invalid()
        decimal = Decimal(text)
        if not decimal.is_finite() or float(decimal) != state['intercept']:
            invalid()
        coefficients = parameters['coefficients']
        if not isinstance(coefficients, list) or len(coefficients) != count:
            invalid()
        for value in [*coefficients, parameters['intercept']]:
            if value is not None and (type(value) not in (int, float) or not math.isfinite(value)):
                invalid()
    except (KeyError, TypeError, ValueError, OverflowError, InvalidOperation):
        invalid()
    return state


def predict(parameters, values):
    values = np.asarray(values, dtype=float)
    state = validate(parameters, values.shape[1])
    anchor, scale = np.asarray(state['anchor']), np.asarray(state['prescale'])
    coefficients = np.asarray(state['coefficients'])
    with np.errstate(over='ignore', invalid='ignore', divide='ignore', under='ignore'):
        difference = values - anchor
        coordinates = np.where(np.isfinite(difference), difference / scale, values / scale - anchor / scale)
        # An unused predictor cannot turn a valid intercept into 0*Infinity.
        coordinates[:, coefficients == 0] = 0
        normalized = dot(coordinates,coefficients,state['intercept'])
        predicted = state['target_anchor'] + state['target_scale'] * normalized
    # Only a bounded prediction batch reaches Python. Rare inverse-affine
    # cancellation must not mark a mathematically finite output as Infinity.
    for index in np.flatnonzero(~np.isfinite(predicted) & np.isfinite(normalized)):
        with localcontext() as context:
            context.prec = 1100
            exact = Decimal.from_float(state['target_anchor']) + Decimal.from_float(state['target_scale']) * Decimal.from_float(float(normalized[index]))
        predicted[index] = float(exact)
    raw_coefficients = parameters['coefficients']
    if parameters['intercept'] is not None and all(value is not None for value in raw_coefficients):
        with np.errstate(over='ignore', invalid='ignore', under='ignore'):
            raw = dot(values,raw_coefficients,parameters['intercept'])
        tiny_intercept = state['intercept'] == 0 and Decimal(state.get('intercept_text', '0')) != 0
        use_raw = np.isfinite(raw) & (~np.isfinite(predicted) | tiny_intercept)
        predicted[use_raw] = raw[use_raw]
    return predicted
