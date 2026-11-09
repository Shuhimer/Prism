"""Versioned, persisted whole-column statistics shared by recommendations and AI."""
from threading import RLock
from contextlib import nullcontext
from ... import storage

VERSION = 1
_locks = [RLock() for _ in range(32)]


def local_lock(identifier):
    return _locks[hash((str(storage.catalog_path()), identifier)) % len(_locks)]


def complete(profile):
    summaries = {item['column']: item for item in profile.get('summary', [])}
    if not profile.get('columns') or profile.get('statistics_version') != VERSION:
        return False
    required = {'count', 'mean', 'min', 'max', 'std', 'median', 'non_binary', 'unique_finite'}
    for column in profile['columns']:
        if not column['numeric']:
            continue
        summary = summaries.get(column['name'], {})
        if not required <= summary.keys():
            return False
        n = summary['count']
        # Legacy overflowed moments were stored as NULL without a reason. Repair
        # only those ambiguous profiles; explicit new numeric statuses are final.
        for key, minimum in [('mean', 1), ('median', 1), ('std', 2)]:
            if n >= minimum and summary[key] is None and summary.get(key + '_status') not in {'overflow', 'underflow'}:
                return False
        if n >= 2 and summary['std'] == 0 and summary['min'] != summary['max']:
            return False
    return True


@storage.pinned_entry
def ensure(identifier):
    """Old profiles upgrade once; new registrations already contain these fields.

    Persist against the physical version, never the mutable online dataset alias.
    The small lock pool coalesces local requests without retaining dataset IDs.
    A dedicated PostgreSQL advisory lock coalesces requests across cluster pods.
    """
    profile = storage.get(identifier)
    if complete(profile):
        return profile
    physical = storage.resolve_identifier(identifier)
    from ...cluster.context import enabled, identity
    distributed = nullcontext()
    if enabled():
        from ...cluster import db
        distributed = db.dataset_statistics_lock(f'{identity().workspace}:statistics:{physical}')
    with local_lock(physical), distributed:
        profile = storage.get(identifier)
        if complete(profile):
            return profile
        from ... import execution
        computed = execution.profile(physical)
        # Immutable preparation evidence survives a statistics-format upgrade.
        if profile.get("quality") is not None:
            computed["quality"] = profile["quality"]
        if enabled():
            from ...cluster import repository
            repository.upgrade_dataset_statistics(physical, computed)
        else:
            import json
            with storage.connect() as conn:
                conn.execute('UPDATE datasets SET profile_json=? WHERE id=?',
                             (json.dumps(computed, ensure_ascii=False, allow_nan=False), physical))
        return storage.get(identifier)


def candidate_stats(profile):
    return {item['column']: {
        'count': item['count'], 'joint_count': item['count'],
        'unique_count': item['unique_finite'], 'unique_approximate': item.get('unique_approximate', False),
        'mean': item['mean'], 'std': item['std'], 'min': item['min'], 'max': item['max'],
        'non_binary': item['non_binary'],
    } for item in profile['summary']}
