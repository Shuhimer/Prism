"""Uniform point sampling without full-population priority sorting.

Only use known row counts when saved metadata proves both coordinates complete
and finite for the entire source. Filtering cannot introduce missing values.
Sparse/legacy schemas retain the existing priority-sample fallback.
"""
import numpy as np
from ... import engine


def complete_coordinates(profile, names):
    columns={column['name']:column for column in profile['columns']}
    summaries={value['column']:value for value in profile.get('summary',[])}
    for name in names:
        column=columns.get(name)
        if not column:return False
        if engine.temporal(column['dtype']):
            if column.get('missing')!=0:return False
        elif summaries.get(name,{}).get('count')!=profile['rows']:
            return False
    return True


def indices(population, size):
    """O(sample-size) state; never allocate an array of every population row."""
    if not 0<=size<=population:raise ValueError('Sample size must fit the population')
    # Floyd sampling uses only k random draws and k stored indices. NumPy's
    # choice heuristic may allocate an entire population for denser samples.
    selected=set()
    draws=np.random.default_rng(42).integers(np.arange(population-size+1,population+1,dtype=np.int64))
    for upper,draw in zip(range(population-size,population),draws):
        value=int(draw)
        selected.add(upper if value in selected else value)
    return sorted(selected)
