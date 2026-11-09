"""Bounded model displays; a strip ordinate never invents a measured feature."""
import numpy as np


def scatter(values, axes, *, labels=None, group='PCA', indexes=None, limit=5000):
    values = np.asarray(values)
    if values.ndim != 2 or values.shape[1] < 1:
        raise ValueError('A model display needs at least one actual coordinate.')
    indexes = list(range(min(len(values), limit))) if indexes is None else list(indexes)[:limit]
    strip = values.shape[1] == 1
    plot = {
        'kind': 'scatter', 'x_label': axes[0],
        'y_label': 'Display strip (not a measured variable)' if strip else axes[1],
        'data': [{'x': float(values[i, 0]), 'y': 0.0 if strip else float(values[i, 1]),
                  'group': str(labels[i]) if labels is not None else group, 'size': 1}
                 for i in indexes],
    }
    if strip:
        plot['projection'] = {'kind': 'one_dimensional_strip', 'coordinate_count': 1,
                              'axes': [axes[0]], 'y_display_only': True}
    return plot


def annotate(result):
    if (result.get('plot') or {}).get('projection', {}).get('y_display_only'):
        result['projection'] = dict(result['plot']['projection'])
        result.setdefault('notes', []).append(
            'One-dimensional strip: the vertical coordinate is fixed at zero for display only; '
            'it is not another measured variable or model input.')
    return result
