"""Rendering budgets never silently turn a full-population request into a sample."""
import os
from fastapi import HTTPException


def budget(config, legacy_cap=None):
    maximum = max(1, int(os.environ.get('PRISM_CHART_MAX_FULL_POINTS', '200000')))
    if config.kind not in {'scatter','bubble'}:
        return min(config.max_points, legacy_cap or 5000)
    return maximum if config.point_mode=='full' else min(config.max_points,maximum)


def overflow(config, cap):
    if config.point_mode=='full' or config.kind in {'scatter','bubble'} and config.max_points>cap:
        raise HTTPException(422, f'This request exceeds the server rendering limit of {cap:,} points. Use a smaller sample, filters, or the 2D density chart to aggregate the full population. Administrators can configure PRISM_CHART_MAX_FULL_POINTS.')


def note(config, count, sampled):
    return f'{count:,} valid points displayed · '+('deterministic sample of filtered rows' if sampled else 'all valid filtered rows; no sampling')
