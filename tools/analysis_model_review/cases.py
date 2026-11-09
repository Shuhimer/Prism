"""Deterministic, method-specific review inputs for the sequential audit."""
import numpy as np
import pandas as pd

from app.analysis import AnalysisConfig
from app.features.analytics.catalog import CATEGORIES
from app.features.analytics.feature_policy import feature_policy
from app.features.analytics.additional.catalog import METHODS as ADDITIONAL
from tests.support.analysis import apply_expansion_settings

CANONICAL = [method for category in CATEGORIES for method in category['methods']]
CLASSIFICATION = set(next(group['methods'] for group in CATEGORIES if group['id'] == 'classification'))


def frame(round_number):
    seed = 901 + 1000 * (round_number - 1)
    rng = np.random.default_rng(seed)
    n = 180 + 20 * (round_number - 1)
    profile = (round_number - 1) % 3 + 1
    row = np.arange(n)
    x, z, w = rng.normal(size=n), rng.normal(size=n), rng.normal(size=n)
    four = np.array(['g1', 'g2', 'g3', 'g4'])[row % 4]
    offset = pd.Series(four).map({'g1': -3., 'g2': -1., 'g3': 1., 'g4': 3.}).to_numpy()
    class_values = np.where(x > 0, 'positive', 'negative')
    group_values = np.where(row % 2, 'A', 'B')
    category_a, category_b = (row % 2 == 0).astype(int), (row % 3 == 0).astype(int)
    if profile == 2:
        class_values = x > 0
        group_values = row % 2 == 1
        category_a, category_b = (row % 2 == 0), (row % 3 == 0)
        four = row % 4
        offset = pd.Series(four).map({0:-3.,1:-1.,2:1.,3:3.}).to_numpy()
    elif profile == 3:
        class_values = (x > 0).astype(int)
        group_values = row % 2
        category_a = np.where(row % 2 == 0, 'yes', 'no')
        category_b = np.where(row % 3 == 0, 'yes', 'no')
    result = pd.DataFrame({
        'x': x, 'z': z, 'w': w, 'y': 2*x + z + rng.normal(0, .3, n),
        'group': group_values, 'class': class_values,
        'order': row, 'timestamp': pd.date_range('2021-01-01', periods=n, freq='D'),
        'duration': rng.exponential(10, n) + .1, 'event': row % 2,
        'a': (row % 2 == 0).astype(int), 'b': (row % 3 == 0).astype(int),
        'cat_a': category_a, 'cat_b': category_b,
        'bool_peer': row % 5 == 0, 'text_peer': np.where(row % 5 == 0, 'yes', 'no'),
        'rhs': np.full(n, 10.), 'relation': np.full(n, '<='),
        'mixed_group4': four, 'mixed_y': offset + 2*np.nan_to_num(x) + rng.normal(0, .5, n),
        'pos_x': np.abs(x) + .1, 'pos_z': np.abs(z) + .1,
        'text_feature': np.where(row % 2, 'north', 'south'),
        'bool_feature': row % 2 == 0, 'date_feature': pd.date_range('2022-01-01', periods=n),
        'constant': np.ones(n), 'empty': np.full(n, np.nan), 'customer_id': row,
        'outsider': rng.normal(size=n) * 1e9,
    })
    if profile == 2:
        result.loc[::11, 'x'] = np.nan
        result.loc[::7, 'z'] = np.nan
        result.loc[::13, 'text_feature'] = None
        result['bool_feature'] = result['bool_feature'].astype(object)
        result.loc[::17, 'bool_feature'] = None
    if profile == 3:
        result = result[['outsider', 'constant', 'empty', *[c for c in result if c not in {'outsider','constant','empty'}]]]
        result.loc[::19, 'y'] = np.nan
    return result


def request(method, profile_number=1, **changes):
    values = dict(method=method, features=['x', 'z'], target='y', group='group',
                  order_column='order', event_column='event', observation_unit='independent')
    spec = ADDITIONAL.get(method)
    if method in CLASSIFICATION: values['target'] = 'class'
    if method in {'kaplan_meier', 'cox_ph'}:
        values.update(features=['x', 'z'] if method == 'cox_ph' else [], target='duration')
    if method == 'association_rules': values['features'] = ['a', 'b']
    if method in {'chi_square', 'fisher_exact', 'mcnemar'}: values['features'] = ['cat_a', 'cat_b']
    if method == 'friedman': values['features'] = ['x', 'z', 'w']
    if method in {'cusum', 'pettitt', 'autoregression', 'ruptures'}:
        values['features'] = ['w'] if method != 'ruptures' else ['w', 'pos_x']
    if spec:
        family = spec['family']
        values['features'] = ['x', 'z']
        if family in {'classification'}: values['target'] = 'class'
        if family == 'mixed': values.update(target='mixed_y', group='mixed_group4')
        if family == 'grouped': values.update(features=['x'], group='group')
        if family == 'independent': values['features'] = ['x', 'z']
        if family == 'forecast': values.update(features=['w'], order_column='timestamp' if method == 'prophet' else 'order')
        if family in {'association'}: values['features'] = ['a', 'b']
        if family == 'optimization': values.update(features=['a','b'], target='rhs', group='relation', objective={'a':1.,'b':1.}, integer_features=['a'] if method == 'mixed_integer_programming' else [], algorithm_parameters={'direction':'maximize'})
        if family == 'embedding' and method == 'nmf': values['features'] = ['pos_x', 'pos_z']
    values = apply_expansion_settings(values, method)
    if method in CLASSIFICATION: values['target'] = 'class'
    if method in {'chi_square','fisher_exact','mcnemar'}:
        values['features'] = ['cat_a','cat_b']
    if method == 'mcnemar':
        from app.features.analytics.mcnemar import category_token
        positive = 1 if profile_number == 1 else True if profile_number == 2 else 'yes'
        values['positive_category'] = category_token(positive)
    values.update(changes)
    return AnalysisConfig(**values)


def arity_cases(spec):
    policy = feature_policy(spec.method)
    if policy['mode'] == 'survival': return []
    primary = list(spec.features)
    if not primary: return []
    single = [primary[0]]
    size = max(2, policy['minimum'])
    multi = primary[:size]
    safe_pool = ['x','z','w','pos_x','pos_z','a','b']
    for name in safe_pool:
        if len(multi) >= size: break
        if name not in multi: multi.append(name)
    if policy['mode'] in {'paired','categorical_pair','binary_paired'}:
        return [('single', single), ('pair', primary)]
    if len(multi) < 2: multi = [*primary, next(name for name in safe_pool if name not in primary)]
    return [('single', single), ('multi', multi)]
