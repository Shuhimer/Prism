"""Bounded key-overlap evidence. Samples never certify full-population uniqueness."""
from ... import engine, storage
from fastapi import HTTPException
from . import service


@storage.metadata_entry
@storage.pinned_entry
def inspect(request):
    edge, limit = request.relationship, request.max_rows
    if edge.source == edge.target:
        raise HTTPException(422, 'Choose different datasets.')
    profiles = {identifier: storage.metadata_profile(identifier) for identifier in (edge.source, edge.target)}
    service.validate_keys(edge, profiles)
    aliases = [f'k{i}' for i in range(len(edge.keys))]
    sources = []
    for identifier, side in ((edge.source, 'source'), (edge.target, 'target')):
        selected = ','.join(f'{engine.ident(getattr(key, side))} AS {name}' for key, name in zip(edge.keys, aliases))
        sources.append(f'SELECT {selected} FROM ({engine.source(identifier)}) LIMIT {limit}')
    valid = ' AND '.join(f'{key} IS NOT NULL' for key in aliases)
    matching = ' AND '.join(f'a.{key}=b.{key}' for key in aliases)
    keys = ','.join(aliases)
    with engine.session() as conn:
        row = conn.execute(f'''WITH a AS MATERIALIZED ({sources[0]}), b AS MATERIALIZED ({sources[1]})
            SELECT (SELECT count(*) FROM a), (SELECT count(*) FROM b),
              (SELECT count(*) FROM a WHERE {valid}), (SELECT count(*) FROM b WHERE {valid}),
              (SELECT count(*) FROM (SELECT DISTINCT {keys} FROM a WHERE {valid})),
              (SELECT count(*) FROM (SELECT DISTINCT {keys} FROM b WHERE {valid})),
              (SELECT count(*) FROM a WHERE EXISTS (SELECT 1 FROM b WHERE {matching})),
              (SELECT count(*) FROM b WHERE EXISTS (SELECT 1 FROM a WHERE {matching}))''').fetchone()
    left, right, nl, nr, ul, ur, ml, mr = map(int, row)
    complete = all(profiles[identifier]['rows'] <= limit for identifier in profiles)
    def stats(identifier, rows, nonnull, unique, matched):
        return {'dataset_id': identifier, 'version_id': profiles[identifier].get('version_id', identifier),
                'total_rows': profiles[identifier]['rows'], 'examined_rows': rows,
                'null_key_rows': rows - nonnull, 'distinct_keys': unique,
                'duplicate_key_rows': nonnull - unique, 'matched_rows': matched,
                'unmatched_rows': nonnull - matched, 'match_fraction': matched / nonnull if nonnull else None}
    return {'source': stats(edge.source, left, nl, ul, ml), 'target': stats(edge.target, right, nr, ur, mr),
            'scope': 'full' if complete else 'first_rows', 'max_rows': limit,
            'cardinality': ('one_to_one' if ul == nl and ur == nr else 'one_to_many' if ul == nl else 'many_to_one' if ur == nr else 'many_to_many') if complete and nl and nr else None,
            'business_meaning_verified': False,
            'warning': 'Sample overlap is not population coverage. Execution rechecks full-data key uniqueness.' if not complete else 'Matching values do not establish business meaning or causality.'}
