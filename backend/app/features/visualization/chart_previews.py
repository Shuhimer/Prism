"""A bounded read of co-visible builder previews from a single dataset snapshot."""
from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator

from ... import execution, storage
from ...charts import ChartRequest
from ...measurements import measured


class PreviewBatch(BaseModel):
    charts: list[ChartRequest] = Field(min_length=1, max_length=4)

    @model_validator(mode='after')
    def compatible(self):
        for chart in self.charts:
            if (chart.kind != 'scatter' or chart.point_mode != 'sample'
                or chart.max_points > 5000 or chart.x != self.charts[0].x
                or chart.x_type not in {'auto', 'value'} or chart.time_unit != 'raw'
                or chart.metric or chart.group or chart.size or chart.cross_filters
                or chart.related_filters or chart.relationship_revision is not None
                or chart.filter_column):
                raise ValueError('Group only unfiltered scatter previews with the same X and up to 5,000 points each.')
        return self


@storage.pinned_entry
@measured
@storage.chart_entry
def run(identifier, batch):
    from ...result_basis import input_snapshot
    from .point_preview_group import prepare

    configs = [chart.model_copy(update={'preview_only': True}) for chart in batch.charts]
    values = prepare(identifier, configs) if execution.backend() == 'polars' else [None] * len(configs)
    snapshot = input_snapshot(identifier) if any(value is not None for value in values) else None
    results = []
    for config, value in zip(configs, values, strict=True):
        try:
            chart = execution.chart(identifier, config) if value is None else execution.finish_chart(identifier, config, value, snapshot=snapshot)
        except HTTPException as exc:
            if exc.status_code != 422:
                raise
            results.append({'error': str(exc.detail)})
        else:
            results.append({'value': chart})
    return {'results': results}
