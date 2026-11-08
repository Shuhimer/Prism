"""Bounded density/noise aggregates, separate from public artifact diagnostics."""
import math

FIELDS = frozenset({'cluster_count', 'noise_count', 'noise_fraction', 'fitted_rows', 'displayed_rows',
                    'source_rows', 'eligible_rows', 'excluded_invalid_rows', 'effective_min_samples',
                    'min_samples_convention', 'coordinate_space', 'mean_membership_strength',
                    'clustered_mean_membership_strength', 'profiled_clusters', 'omitted_clusters',
                    'profiled_members', 'omitted_clustered_members', 'status', 'membership_denominator', 'feature_count'})
SETTINGS = frozenset({'min_cluster_size', 'min_samples', 'cluster_selection_epsilon',
                      'cluster_selection_method', 'allow_single_cluster', 'metric', 'algorithm', 'n_jobs', 'copy'})
BUDGET = frozenset({'row_budget', 'max_fit_rows', 'max_features', 'features', 'work_units_limit',
                    'estimated_work_units', 'distance_memory_limit_bytes', 'estimated_distance_memory_bytes', 'policy'})
TABLES = {'Density clusters': frozenset({'cluster', 'count', 'fraction', 'mean_membership_strength'}),
          'Noise summary': frozenset({'noise_count', 'noise_fraction', 'fitted_rows'})}


def scalar(value):
    return value is None or isinstance(value, (str, bool, int)) or isinstance(value, float) and math.isfinite(value)


def authorized_density_receipt(value):
    if not isinstance(value, dict):return None
    result = {key: item for key, item in value.items() if key in FIELDS and scalar(item)}
    for key, limit in (('features', 20), ('projection_features', 2), ('constant_features', 20)):
        if isinstance(value.get(key), list):result[key] = [name for name in value[key][:limit] if isinstance(name, str)]
    for key, allowed in (('settings', SETTINGS), ('resource_budget', BUDGET)):
        if isinstance(value.get(key), dict):
            result[key] = {name: item for name, item in value[key].items() if name in allowed and scalar(item)}
    return result


def public_density_receipt(value, *, projection_features=None, selection=None):
    result = authorized_density_receipt(value)
    if result is None:return None
    features = result.pop('features', [])
    constants = result.pop('constant_features', [])
    rendered = [name for name in (projection_features or [])[:2] if isinstance(name, str) and name in features]
    result.update(feature_count=len(features), projection_features=rendered,
                  constant_features=[name for name in rendered if name in constants], constant_feature_count=len(constants))
    if isinstance(selection, dict):
        for key in ('population_rows', 'eligible_rows', 'selected_rows', 'excluded_invalid_rows', 'unselected_eligible_rows', 'seed'):
            item = selection.get(key)
            if type(item) is int and item >= 0:result[key] = item
    return result


def authorized_density_tables(source):
    tables = []
    for table in source.get('tables', []):
        allowed = TABLES.get(table.get('title'))
        if allowed is None:continue
        columns = [name for name in table.get('columns', []) if name in allowed]
        tables.append({'title': table['title'], 'columns': columns,
                       'rows': [{key: row.get(key) for key in columns if scalar(row.get(key))}
                                for row in table.get('rows', [])[:50]]})
    return tables


def authorized_density_profiles(source):
    value = source.get('density_model') or {}
    features = [name for name in value.get('features', [])[:20] if isinstance(name, str)]
    sizes = next((table.get('rows', []) for table in source.get('tables', []) if table.get('title') == 'Density clusters'), [])
    means = next((table.get('rows', []) for table in source.get('tables', []) if table.get('title') == 'Cluster means'), [])
    positions = {feature: index for index, feature in enumerate(features)}
    profiles = {row['cluster']: {'cluster': row['cluster'], 'count': row.get('count'), 'means': [None] * len(features)}
                for row in sizes[:50] if type(row.get('cluster')) is int}
    seen, nonfinite, omitted_text, nonfinite_count = set(), [], 0, 0
    for row in means[:1000]:
        cluster, feature = row.get('cluster'), row.get('feature')
        if type(cluster) is not int or cluster not in profiles or feature not in positions:continue
        index = positions[feature]
        number = row.get('mean')
        profiles[cluster]['means'][index] = number if isinstance(number, (int, float)) and not isinstance(number, bool) and math.isfinite(number) else None
        seen.add((cluster, index))
        if row.get('status') != 'finite':
            nonfinite_count += 1
            status = row.get('status') if scalar(row.get('status')) else 'unavailable'
            profiles[cluster].setdefault('mean_statuses', ['finite'] * len(features))[index] = status
            entry = {'cluster': cluster, 'feature_index': index, 'status': status}
            if len(nonfinite) < 40:
                if isinstance(row.get('text'), str):entry['text'] = row['text'][:200]
                nonfinite.append(entry)
            elif isinstance(row.get('text'), str):omitted_text += 1
    return {'features': features, 'clusters': list(profiles.values()), 'nonfinite_means': nonfinite,
            'nonfinite_mean_count': nonfinite_count,
            'missing_mean_cells': len(profiles) * len(features) - len(seen), 'omitted_nonfinite_texts': omitted_text,
            'observation_assignments_included': False, 'membership_vectors_included': False,
            'profile_scope': 'Largest bounded density clusters only; model receipt reports omitted clusters/members separately from noise.'}
