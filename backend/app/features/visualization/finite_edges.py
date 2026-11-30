"""Bounded represented-Float64 bin edges; source classifiers use these same edges."""
from decimal import Decimal,localcontext
import math
import numpy as np


def finite_edges(low,high,bins):
    if not (math.isfinite(low) and math.isfinite(high)) or low>high or not 1<=bins<=60:
        raise ValueError('Finite ordered endpoints and 1–60 bins are required.')
    if low==high:return [low,high]
    # Preserve the established ordinary grid exactly when it is representable.
    # Only overflowed or duplicate-edge grids need the high-precision fallback.
    if math.isfinite(high-low):
        grid=np.linspace(low,high,bins+1)
        if all(math.isfinite(v) for v in grid) and all(a<b for a,b in zip(grid,grid[1:])):
            return [float(v) for v in grid]
    with localcontext() as context:
        context.prec=1600
        lo,hi=Decimal.from_float(float(low)),Decimal.from_float(float(high))
        values=[low]+[float((lo*(bins-i)+hi*i)/bins) for i in range(1,bins)]+[high]
    return sorted(set(values))


def sql_bucket(name,edges,literal,*,balanced=False):
    if edges[0]==edges[-1]:return '0'
    if balanced:
        def search(first, last):
            if first == last:
                return str(first)
            middle = (first + last + 1) // 2
            lower = search(first, middle - 1)
            upper = search(middle, last)
            return f'CASE WHEN {name}<{literal(edges[middle])} THEN {lower} ELSE {upper} END'

        # Compare only actual interior edges. Equality moves right, so the final
        # bin still includes the observed maximum without any coordinate arithmetic.
        return search(0, len(edges) - 2)
    terms=' '.join(f'WHEN {name}<{literal(edge)} THEN {i}' for i,edge in enumerate(edges[1:-1]))
    return f'CASE {terms} ELSE {len(edges)-2} END' if terms else '0'


def histogram_result(result,column,edges,counts,requested):
    from ...charts import selection,range_condition
    def label(a,b):
        short=f'{a:.3g}–{b:.3g}'
        return f'{a!r}–{b!r}' if a!=b and f'{a:.3g}'==f'{b:.3g}' else short
    n=len(edges)-1
    result['data']=[{'label':label(edges[i],edges[i+1]),'value':counts.get(i,0)} for i in range(n)]
    result['selections']=[selection(f'{column}: {edges[i]!r}–{edges[i+1]!r}',range_condition(column,edges[i],edges[i+1],i==n-1)) for i in range(n)]
    valid=sum(counts.values())
    result['histogram']={'bins_requested':requested,'bins_actual':n,'edges':edges,'valid_rows':valid,'excluded_rows':result['source_rows']-valid,
        'coordinate_type':'finite_float64','boundary_rule':'Distinct represented edges; [lower,upper), final bin closed; constant axis equality.',
        'edge_construction':'Legacy finite strictly increasing linear grid; otherwise high-precision convex interpolation of represented Float64 endpoints and deduplication.',
        'constant':edges[0]==edges[-1]}
    result['note']='Full finite-measurement counts · distinct represented Float64 boundaries · final bin closed · constant measurement equality, no padding'
    return result
