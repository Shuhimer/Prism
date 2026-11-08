"""Bounded clustering diagnostics that cannot invalidate a fitted model."""
import numpy as np
from sklearn.metrics import silhouette_score


def bounded_silhouette(values, labels, limit=1000):
    """Use a reproducible uniform sample, explicitly report degenerate samples.

    A rare cluster may be absent from a uniform sample even when the fitted
    population has multiple clusters. Its diagnostic is unavailable, while the
    fitted model and other results remain valid. Do not oversample rare groups:
    that would silently change the weighting of this diagnostic.
    """
    n=len(labels)
    indexes=np.random.RandomState(42).permutation(n)[:limit] if n>limit else np.arange(n)
    selected_labels=np.asarray(labels)[indexes]
    count=len(np.unique(selected_labels))
    if not 1<count<len(indexes):
        return None,'Silhouette is unavailable: the bounded evaluation sample has fewer than two clusters or no within-cluster pairs. The fitted model is retained.'
    score=float(silhouette_score(np.asarray(values)[indexes],selected_labels))
    note=f'Silhouette uses a reproducible uniform sample of {len(indexes):,} fitted observations; it is not a whole-population score.' if n>limit else ''
    return score,note
