"""Combine stored widget constraints with the additional selections from the viewer."""
from fastapi import HTTPException


def combined_chart_filters(chart, cross_filters, related_filters, relationship_revision):
    direct = [*chart.cross_filters, *cross_filters]
    related = [*chart.related_filters, *related_filters]
    if len(direct) > 100:
        raise HTTPException(422, '연동 필터는 저장된 조건을 포함해 100개 이하여야 합니다.')
    if len(related) > 20:
        raise HTTPException(422, 'Relationship filters including saved conditions must not exceed 20.')
    if (chart.related_filters and (related_filters or relationship_revision is not None)
            and relationship_revision != chart.relationship_revision):
        raise HTTPException(409, 'Relationships changed. Reload the dashboard.')
    revision = chart.relationship_revision if chart.related_filters else relationship_revision
    return {'cross_filters': direct, 'related_filters': related, 'relationship_revision': revision}
