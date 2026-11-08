"""Full bounded directed relationships with typed identities and native predicates."""
from decimal import Decimal, localcontext
import json
import math
import re

from fastapi import HTTPException

from ... import engine as e
from ...charts import selection
from ..analytics.categorical import allowed_dtype

NODE_LIMIT = 100
EDGE_LIMIT = 1000
PROBE_ROWS = 10000


def _identity(key, dtype):
    if e.numeric(dtype):
        value = Decimal(key)
        with localcontext() as context:
            context.prec = 120
            label = '0' if value == 0 else format(value.normalize(), 'f')
        kind = 'number'
    elif dtype.upper() in {'BOOL', 'BOOLEAN'}:
        kind, label = 'boolean', key.lower()
    else:
        kind, label = 'string', key
    token = json.dumps([kind, label], ensure_ascii=False, separators=(',', ':'))
    display = json.dumps(label, ensure_ascii=False) if kind == 'string' else label
    return token, display, kind


def _check_caps(rows, types):
    identities = set()
    for row in rows:
        identities.add(_identity(row.get('ia', row['sa']), types[0])[0])
        identities.add(_identity(row.get('ib', row['sb']), types[1])[0])
    if len(identities) > NODE_LIMIT:
        raise HTTPException(422, 'Network supports at most 100 nodes across the full filtered graph. Filter endpoints; no hidden top-k or sampling is applied.')
    if len(rows) > EDGE_LIMIT:
        raise HTTPException(422, 'Network supports at most 1000 aggregated directed edges. Filter relationships; no hidden edge cut is applied.')


def _condition(name, key, dtype):
    # Native FLOAT grouping treats both signs as one zero identity, while its
    # lossless VARCHAR predicate distinguishes them. Select both spellings.
    floating = dtype.upper() in {'FLOAT', 'REAL', 'DOUBLE', 'FLOAT4', 'FLOAT8'}
    values = ['0.0', '-0.0'] if floating and Decimal(key) == 0 else [key]
    return {'column': name, 'operator': 'in', 'values': values}


def _render(value):
    number = float(value)
    status = 'overflow' if not math.isfinite(number) else 'underflow' if number == 0 and value != 0 else 'finite'
    return None if status == 'overflow' else number, format(value, 'f'), status


def run(source, result):
    c = source.config
    if c.metric is not None:
        raise HTTPException(422, 'Network uses raw endpoint columns and optional raw numeric weights; materialize saved metric formulas first.')
    roles = [c.x, c.group]
    if not all(name in source.columns for name in roles):
        raise HTTPException(422, 'Network requires source and target columns.')
    types = [source.connection.execute(f'DESCRIBE SELECT {e.ident(name)} FROM ({source.sql})').fetchone()[1] for name in roles]
    if not all(allowed_dtype(dtype) for dtype in types):
        raise HTTPException(422, 'Network endpoints require scalar string, boolean, or finite numeric identities.')
    weighted = bool(c.y)
    if weighted and (c.y not in source.columns or not e.numeric(source.columns[c.y])):
        raise HTTPException(422, 'Network edge weights require a numeric column.')
    a, b = map(e.ident, roles)
    w = e.ident(c.y) if weighted else '1'
    base = f'SELECT {a} AS a,{b} AS b,{w} AS w FROM ({source.sql}) AS network_input'
    valid = ['a IS NOT NULL', 'b IS NOT NULL']
    for name, dtype in zip(['a', 'b'], types):
        if e.numeric(dtype):
            valid.append(f'isfinite({name})')
    if weighted:
        valid.extend(['w IS NOT NULL', 'isfinite(w)', 'w>=0'])
    valid_sql = ' AND '.join(valid)
    # FLOAT32's shortest VARCHAR can equal a different DOUBLE value's text.
    # Lossless FLOAT32->DOUBLE widening is only for canonical node identity;
    # original native role keys still supply the membership predicates.
    identity_expressions = [f'CAST(CAST({name} AS DOUBLE) AS VARCHAR)' if dtype.upper() in {'FLOAT', 'REAL', 'FLOAT4'} else f'CAST({name} AS VARCHAR)' for name, dtype in zip(['a', 'b'], types)]
    role_keys = [f"CASE WHEN {name}=0 THEN '0.0' ELSE CAST({name} AS VARCHAR) END" if dtype.upper() in {'FLOAT', 'REAL', 'DOUBLE', 'FLOAT4', 'FLOAT8'} else f'CAST({name} AS VARCHAR)' for name, dtype in zip(['a', 'b'], types)]
    keys = f'{role_keys[0]} AS sa,{role_keys[1]} AS sb,{identity_expressions[0]} AS ia,{identity_expressions[1]} AS ib'
    # Prefix rejection is a proof only. A prefix with few distinct pairs never
    # substitutes for complete-source validation or native full grouping.
    prefix = f'SELECT * FROM ({base}) LIMIT {PROBE_ROWS}'
    proof = source.rows(f'SELECT {keys} FROM ({prefix}) WHERE {valid_sql} GROUP BY a,b LIMIT {EDGE_LIMIT+1}')
    _check_caps(proof, types)
    invalid = source.rows(f'SELECT count(*) AS n FROM ({base}) WHERE NOT ({valid_sql})')[0]['n']
    if invalid:
        raise HTTPException(422, f'Network found {invalid} invalid rows: endpoints must be non-null finite scalar identities and weights must be non-null finite nonnegative values. Filter or prepare these rows; relationships are never silently dropped.')
    bounded = source.rows(f'SELECT {keys},count(*) AS n FROM ({base}) GROUP BY a,b LIMIT {EDGE_LIMIT+1}')
    _check_caps(bounded, types)
    if not bounded:
        raise HTTPException(422, 'Network requires at least one relationship.')
    exact = False
    scale_digits = 0
    if weighted:
        weight_type = source.connection.execute(f'DESCRIBE SELECT {w} FROM ({source.sql})').fetchone()[1]
        decimal_match = re.match(r'DECIMAL\(\d+,\s*(\d+)\)', weight_type)
        exact = bool(decimal_match) or 'INT' in weight_type
        scale_digits = int(decimal_match.group(1)) if decimal_match else 0
        if exact:
            coefficient = "CAST(replace(CAST(w AS VARCHAR),'.','') AS BIGNUM)" if decimal_match else 'CAST(w AS BIGNUM)'
            summaries = source.rows(f'SELECT {keys},CAST(sum({coefficient}) AS VARCHAR) AS total FROM ({base}) GROUP BY a,b')
        else:
            scaled = f'SELECT *,max(abs(w)) OVER(PARTITION BY a,b) AS scale FROM ({base})'
            summaries = source.rows(f'SELECT {keys},max(scale) AS scale,fsum(w/nullif(scale,0)) AS total,fsum(w) FILTER(WHERE w!=0 AND w/nullif(scale,0)=0) AS residue FROM ({scaled}) GROUP BY a,b')
        totals = {(row['sa'], row['sb']): row for row in summaries}
    nodes, edges, choices, magnitudes = {}, [], [], []
    with localcontext() as context:
        context.prec = 120
        for row in bounded:
            source_id, source_label, source_type = _identity(row['ia'], types[0])
            target_id, target_label, target_type = _identity(row['ib'], types[1])
            for token, label, kind in [(source_id, source_label, source_type), (target_id, target_label, target_type)]:
                nodes.setdefault(token, {'id': token, 'label': label, 'type': kind, 'source_count': 0, 'target_count': 0})
            nodes[source_id]['source_count'] += row['n']
            nodes[target_id]['target_count'] += row['n']
            value = Decimal(row['n'])
            if weighted:
                summary = totals[(row['sa'], row['sb'])]
                value = Decimal(summary['total']).scaleb(-scale_digits) if exact else Decimal.from_float(summary['scale'] or 0.0)*Decimal.from_float(summary['total'] or 0.0)+Decimal.from_float(summary['residue'] or 0.0)
            number, text, status = _render(value)
            edges.append({'source': source_id, 'target': target_id, 'source_label': source_label, 'target_label': target_label,
                          'value': number, 'value_text': text, 'value_status': status, 'count': row['n'], 'self_loop': source_id == target_id})
            magnitudes.append(value)
            choices.append(selection(f'{source_label} → {target_label} · {row["n"]} source rows',
                                     _condition(c.x, row['sa'], types[0]), _condition(c.group, row['sb'], types[1])))
        maximum = max(magnitudes)
        pairs = {(edge['source'], edge['target']) for edge in edges}
        for edge, value in zip(edges, magnitudes):
            edge['width_ratio'] = float(value/maximum) if maximum else 0.0
            edge['reciprocal'] = not edge['self_loop'] and (edge['target'], edge['source']) in pairs
    ordered = sorted(nodes.values(), key=lambda node: node['id'])
    for i, node in enumerate(ordered):
        angle = 2*math.pi*i/len(ordered)-math.pi/2
        node.update(index=i, x=math.cos(angle), y=math.sin(angle))
    # Stable edge order and parallel selection identity, independent of hash order.
    ordering = sorted(range(len(edges)), key=lambda i: (edges[i]['source'], edges[i]['target']))
    edges, choices = [edges[i] for i in ordering], [choices[i] for i in ordering]
    n = sum(edge['count'] for edge in edges)
    result.update(nodes=ordered, data=edges, edges=edges, selections=choices, x_axis_type='category', y_axis_type='value', x_label=c.x, y_label=c.group,
                  network={'source_rows': n, 'valid_rows': n, 'excluded_rows': 0, 'node_count': len(ordered), 'edge_count': len(edges),
                           'node_limit': NODE_LIMIT, 'edge_limit': EDGE_LIMIT, 'weight_column': c.y or None,
                           'aggregation': 'sum' if weighted else 'count', 'layout': 'deterministic_circle', 'directed': True,
                           'node_interaction': 'information_only', 'edge_selection': 'native_source_AND_target', 'brush': False,
                           'identity_policy': 'Typed canonical numeric/boolean/string nodes; lossless original-role VARCHAR membership; signed floating zero selects both signs.',
                           'weight_policy': 'Exact native integer/Decimal coefficient sums.' if exact else 'Per-edge compensated scaled floating sums; bounded 120-digit reconstruction, not arbitrary-precision floating arithmetic.' if weighted else 'Full source-row counts.',
                           'layout_meaning': 'Presentation only; circle distance does not encode data distance or causality.',
                           'zero_weight_policy': 'Retain relationship; renderer uses a visible minimum stroke.'})
    result['note'] = 'Full filtered directed graph; no hidden edge cut or sampling. Nodes are informational; edge clicks select both native endpoints. Circle positions are presentation only. Zero-weight relationships, cycles, reciprocal edges and self-loops are retained.'
    return result
