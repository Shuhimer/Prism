"""Bounded full-cohort checks for independent grouped recommendations."""
from ... import engine as e
from .group_contracts import group_measurement_statistics, grouped_outcome, source_group_predicate
from .preflight import scan


_METHODS = {'ttest', 'anova', 'mannwhitney', 'levene'}
_LIMIT = 48


def refine(identifier, request, profile, result):
    from .adaptive import budget, full

    if request.method not in _METHODS or request.execution_mode not in {'exact', 'auto'}:
        return result
    if request.execution_mode == 'auto' and not full(request) and profile['rows'] > budget(request):
        return result  # The fitted strata depend on the automatically selected sample.
    columns = {column['name']: column for column in profile['columns']}
    if request.group not in columns:
        return result
    checked = [item for item in result['candidates'] if item['eligible']][:_LIMIT]
    if not checked:
        return result

    group = e.ident(request.group)
    where = source_group_predicate(request.method, request.group, columns[request.group])
    aggregates = []
    for index, item in enumerate(checked):
        terms = group_measurement_statistics(request.method, item['column'])
        aggregates.extend(f'{term} AS {name}{index}' for name, term in terms.items())
    with e.session() as connection:
        groups = scan(connection,
                      f'WITH grouped_candidates AS NOT MATERIALIZED ({e.source(identifier)}), '
                      f'levels AS (SELECT {group} FROM grouped_candidates WHERE {where} GROUP BY {group} LIMIT 21) '
                      f'SELECT {",".join(aggregates)} FROM grouped_candidates WHERE {group} IN (SELECT * FROM levels) '
                      f'GROUP BY {group} LIMIT 21')

    selected = []
    for index, item in enumerate(checked):
        values = [{key: row[f'{key}{index}'] for key in ('n', 'varies')} for row in groups]
        errors, warnings = grouped_outcome(request.method, values)
        if errors:
            item['eligible'] = False
            item['reasons'].insert(0, 'group_cohort_unavailable')
        else:
            selected.append(item['column'])
        if errors or warnings:
            item['group_issues'] = errors + warnings

    result['selected'] = selected[:result['maximum_features']]
    result['candidates'].sort(key=lambda item: (not item['eligible'], -item['score'], item['column']))
    result['group_screening'] = {'checked_columns': len(checked), 'column_limit': _LIMIT}
    result['basis'] += ' Group counts and within-group measurement ranges were checked for the highest-ranked candidates.'
    if not selected:
        result['warnings'].append('The checked measurements do not meet the selected group requirements. Review the group column and measurements.')
    return result
