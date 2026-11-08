"""Bounded authorized hierarchy aggregates and artifact-scoped public diagnostics."""
import math

FIELDS = frozenset({'clusters', 'linkage', 'metric', 'fitted_rows', 'displayed_rows', 'coordinate_space',
                    'merge_count', 'displayed_merges', 'omitted_merges', 'merge_distance_semantics',
                    'feature_count', 'source_rows', 'eligible_rows', 'excluded_invalid_rows',
                    'original_mean_nonfinite_count', 'original_mean_range_status'})
BUDGET = frozenset({'row_budget', 'max_fit_rows', 'max_features', 'features', 'work_units_limit',
                   'estimated_work_units', 'distance_memory_limit_bytes', 'estimated_distance_memory_bytes', 'policy'})
TABLES = {
    'Cluster sizes': (frozenset({'cluster', 'count', 'fraction'}), 20),
    'Cluster means': (frozenset({'cluster', 'feature', 'mean', 'status', 'text'}), 40),
    'Merge profile': (frozenset({'step', 'distance', 'merged_size'}), 40),
}


def scalar(value):
    return value is None or isinstance(value, (str, bool, int)) or isinstance(value, float) and math.isfinite(value)


def authorized_hierarchy_receipt(value):
    if not isinstance(value, dict):return None
    result = {key: item for key, item in value.items() if key in FIELDS and scalar(item)}
    for key, limit in (('features', 20), ('projection_features', 2), ('constant_features', 20)):
        if isinstance(value.get(key), list):
            result[key] = [name for name in value[key][:limit] if isinstance(name, str)]
    if isinstance(value.get('resource_budget'), dict):
        result['resource_budget'] = {key: item for key, item in value['resource_budget'].items() if key in BUDGET and scalar(item)}
    return result


def public_hierarchy_receipt(value, *, projection_features=None, selection=None):
    authorized = authorized_hierarchy_receipt(value)
    if authorized is None:return None
    result = {key: item for key, item in authorized.items() if key not in {'features', 'constant_features', 'projection_features'}}
    features = authorized.get('features', [])
    rendered = [name for name in (projection_features or [])[:2] if isinstance(name, str) and name in features]
    result.update(feature_count=len(features), projection_features=rendered,
                  constant_features=[name for name in rendered if name in authorized.get('constant_features', [])],
                  constant_feature_count=len(authorized.get('constant_features', [])))
    if isinstance(selection, dict):
        for key in ('population_rows', 'eligible_rows', 'selected_rows', 'excluded_invalid_rows', 'unselected_eligible_rows', 'seed'):
            item = selection.get(key)
            if type(item) is int and item >= 0:result[key] = item
    return result


def authorized_hierarchy_tables(source):
    projected, receipts = [], []
    for table in source.get('tables', []):
        contract = TABLES.get(table.get('title'))
        if contract is None:continue
        allowed, limit = contract
        columns = [name for name in table.get('columns', []) if name in allowed]
        rows = table.get('rows', [])
        preview = rows[:limit]
        if table['title'] == 'Cluster means':
            buckets = {}
            for row in rows:
                cluster = row.get('cluster')
                if type(cluster) is int and (cluster in buckets or len(buckets) < 20):
                    buckets.setdefault(cluster, []).append(row)
            preview = []
            for offset in range(20):
                for bucket in buckets.values():
                    if offset < len(bucket) and len(preview) < limit:
                        preview.append(bucket[offset])
        projected.append({'title': table['title'], 'columns': columns,
                          'rows': [{name: row.get(name) for name in columns if scalar(row.get(name))} for row in preview]})
        receipts.append({'title': table['title'], 'source_rows': len(rows), 'returned_rows': min(limit, len(rows)),
                         'omitted_rows': max(0, len(rows) - limit), 'row_limit': limit})
    return projected, {'tables': receipts, 'observation_assignments_included': False, 'leaf_ids_included': False,
                       'cluster_mean_preview': 'Balanced across clusters; complete numeric means are in cluster_profiles.'}


def authorized_cluster_profiles(source):
    model = source.get('agglomerative_model') or {}
    features = [name for name in model.get('features', [])[:20] if isinstance(name, str)]
    sizes = next((table.get('rows', []) for table in source.get('tables', []) if table.get('title') == 'Cluster sizes'), [])
    means = next((table.get('rows', []) for table in source.get('tables', []) if table.get('title') == 'Cluster means'), [])
    positions = {feature: index for index, feature in enumerate(features)}
    profiles = {}
    for row in sizes[:20]:
        cluster = row.get('cluster')
        if type(cluster) is int:
            profiles[cluster] = {'cluster': cluster, 'count': row.get('count'), 'means': [None] * len(features)}
    seen = set()
    for row in means:
        cluster, feature = row.get('cluster'), row.get('feature')
        if type(cluster) is not int or cluster not in profiles or feature not in positions:continue
        index = positions[feature]
        number = row.get('mean')
        profiles[cluster]['means'][index] = number if isinstance(number, (int, float)) and not isinstance(number, bool) and math.isfinite(number) else None
        seen.add((cluster, index))
        if row.get('status') != 'finite':
            profiles[cluster].setdefault('nonfinite_means', []).append({
                'feature_index': index, 'status': row.get('status') if scalar(row.get('status')) else 'unavailable',
                'text': row.get('text') if isinstance(row.get('text'), str) else None})
    return {'features': features, 'clusters': list(profiles.values()),
            'missing_mean_cells': len(profiles) * len(features) - len(seen),
            'observation_assignments_included': False}
