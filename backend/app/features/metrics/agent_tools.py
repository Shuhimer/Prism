"""Read-only agent discovery and validated chart configuration reuse."""
from pydantic import BaseModel, ConfigDict, Field
from ...charts import ChartConfig
from . import service

class MetricList(BaseModel):
    model_config=ConfigDict(extra='forbid')
    dataset_id: str | None = Field(default=None,min_length=1,max_length=200)
    limit: int = Field(default=30,ge=1,le=100)
    offset: int = Field(default=0,ge=0,le=1000000)

class MetricGet(BaseModel):
    model_config=ConfigDict(extra='forbid')
    metric_id: str = Field(min_length=1,max_length=200)
    version: int = Field(ge=1)

class MetricUse(MetricGet):
    chart: ChartConfig


def use(args):
    from ...agent import validate_chart
    metric=service.get(args.metric_id,args.version)
    config=ChartConfig(**{**args.chart.model_dump(),'metric':{'id':args.metric_id,'version':args.version},'y':metric['measure'],'aggregation':metric['aggregation'],
                         'filter_column':metric['filter_column'],'filter_op':metric['filter_op'],'filter_value':metric['filter_value']})
    validate_chart(metric['dataset_id'],config)
    return {'dataset_id':metric['dataset_id'],'metric':{'id':metric['id'],'version':metric['version'],'physical_version_id':metric['physical_version_id']},
            'chart':config.model_dump(),'instruction':'Use this chart in apply_visualization for an explicit request. This tool validates a configuration; it does not create or save a chart.'}
