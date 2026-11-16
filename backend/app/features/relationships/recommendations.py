"""Explainable metadata inference; never treats an inferred link as an applied join."""
from collections import defaultdict
from heapq import nlargest
import re
from uuid import uuid5, NAMESPACE_URL


def normalized(value):
    return re.sub(r'[\W_]', '', value.casefold())


def exact_unique(column, rows):
    return rows > 0 and column.get('unique') == rows and column.get('missing') == 0 and not column.get('unique_approximate')


def infer(profiles, graph):
    from .service import family
    parent = {}

    def root(value):
        while value in parent:
            value = parent[value]
        return value

    for edge in graph.relationships:
        a, b = root(edge.source), root(edge.target)
        if a != b:
            parent[a] = b
    index = defaultdict(list)
    summaries = {identifier: {item['column']: item for item in profile.get('summary', [])}
                 for identifier, profile in profiles.items()}
    for identifier, profile in profiles.items():
        if not profile['rows']:
            continue
        entity = normalized(re.sub(r'\.(csv|json|parquet|xlsx?)$', '', profile.get('name', ''), flags=re.I))
        for column in profile['columns']:
            name = normalized(column['name'])
            if not name or family(column['dtype']) not in {'number', 'time', 'text', 'boolean'}:
                continue
            aliases = {name}
            # customers.id ↔ orders.customer_id: only a narrow, explainable alias.
            if name in {'id', 'key', 'code'} and entity:
                aliases.add(entity + name)
                if entity.endswith('s'):
                    aliases.add(entity[:-1] + name)
            for alias in aliases:
                if alias not in {'id', 'key', 'code', 'index'}:
                    index[(alias, column['dtype'].upper())].append((identifier, column, name != alias, aliases))
    count = 0

    def candidates():
        nonlocal count
        for (name, _), values in index.items():
            for i, (a0, ca0, alias_a, aliases_a) in enumerate(values):
                for b0, cb0, alias_b, aliases_b in values[i + 1:]:
                    if a0 == b0 or root(a0) == root(b0):
                        continue
                    pair = tuple(sorted(((a0, ca0['name']), (b0, cb0['name']))))
                    common = (aliases_a & aliases_b) - {'id', 'key', 'code', 'index'}
                    if name != min(common):
                        continue
                    a, ca, b, cb = a0, ca0, b0, cb0
                    ua, ub = exact_unique(ca, profiles[a]['rows']), exact_unique(cb, profiles[b]['rows'])
                    key_like = name.endswith(('id', 'key', 'code', '번호', '코드'))
                    if not key_like and family(ca['dtype']) != 'text':
                        continue
                    if not (ua or ub or key_like):
                        continue
                    if ub and not ua:
                        a, b, ca, cb, ua, ub = b, a, cb, ca, ub, ua
                    reasons = ['Dataset-qualified key name and matching types' if alias_a or alias_b else 'Matching column names and types',
                               'Unique source key (metadata)' if ua else 'Key-like name; uniqueness not verified']
                    # Numeric/time ranges can disprove a suggested link without scanning rows.
                    ranges = [summaries[a].get(ca['name'], {}), summaries[b].get(cb['name'], {})]
                    if all(r.get('min') is not None and r.get('max') is not None for r in ranges):
                        try:
                            if ranges[0]['max'] < ranges[1]['min'] or ranges[1]['max'] < ranges[0]['min']:
                                continue
                        except TypeError:
                            pass
                    count += 1
                    yield {'id': uuid5(NAMESPACE_URL, repr(pair)).hex, 'source': a, 'target': b,
                           'keys': [{'source': ca['name'], 'target': cb['name']}], 'direction': 'forward',
                           'cardinality': 'one_to_one' if ua and ub else 'one_to_many' if ua else 'many_to_many',
                           'score': (90 if ua else 65) - (8 if alias_a or alias_b else 0), 'reasons': reasons,
                           'warning': 'Value overlap and business meaning are not verified. Confirm before applying.'}
    best = nlargest(100, candidates(), key=lambda c: c['score'])
    return best, count
