"""Allowlisted portable job payloads; never deserialize Python callables from a broker."""
from fastapi import HTTPException


def execute(kind,payload):
    from .. import storage
    with storage.pin_scope(payload.get('_dataset_pins')):
        return _execute(kind,payload)


def _execute(kind,payload):
    from .. import accounts
    accounts.assert_active()
    from ..features.datasets import service as datasets
    from ..query_models import JoinSpec,PivotSpec,TableQuery,CrossFilter
    from ..charts import ChartRequest
    from . import blobs
    if kind in {'connector_query','connector_query_preview'}:
        from ..features.connections.query.execution import run
        result=run(payload['spec'],kind=='connector_query_preview')
        return {'value':result} if kind=='connector_query_preview' else {'dataset_id':result['id']}
    if kind=='connection_test':
        from ..features.connections.probes import run
        return {'value':run(payload)}
    if kind=='chart_previews':
        from ..features.visualization.chart_previews import PreviewBatch, run
        return {'value': run(payload['identifier'], PreviewBatch(**payload['spec']))}
    if kind=='analysis_candidates':
        from ..analysis import AnalysisConfig
        from ..features.analytics.feature_candidates import recommend
        return {'value':recommend(payload['identifier'], AnalysisConfig(**payload['spec']))}
    if kind=='feature_screening':
        from ..features.analytics.feature_screening import FeatureScreeningRequest, screen
        return {'value': screen(payload['identifier'], FeatureScreeningRequest(**payload['spec']))}
    if kind=='distribution':
        from ..features.datasets.distributions import DistributionRequest, distribution
        return {'value': distribution(payload['identifier'], DistributionRequest(**payload['spec']), worker=True)}
    if kind=='report_delivery':
        from .. import report_delivery
        return {'value':report_delivery.run(payload['delivery_id'])}
    if kind in {'prepare','prepare_preview'}:
        from .. import preparation
        result=preparation.run(payload['identifier'],payload['spec'],kind=='prepare_preview')
        return {'value':result} if kind=='prepare_preview' else {'dataset_id':result['id']}
    if kind=='managed_refresh':
        from .. import managed_sources
        value=managed_sources.run_refresh(payload)
        return {'dataset_id':value['id'],'version_id':value['version_id'],'managed_refresh':value}
    if kind in {'agent_chat','agent_metadata','agent_insight','agent_prompts'}:
        from ..agent import dispatch
        return {'value':dispatch(kind,payload)}
    if kind=='upload': result=datasets.ingest(payload['filename'],blobs.local(payload['input_object']),False)
    elif kind in {'connector_postgres','connector_s3','connector_sql','connector_object','connector_jdbc','connector_table'}:
        from .. import connectors, lake_connectors
        result={'connector_postgres':connectors.import_postgres,'connector_s3':connectors.import_s3,'connector_sql':connectors.import_relational,'connector_object':connectors.import_object,'connector_jdbc':connectors.import_jdbc,'connector_table':lake_connectors.import_table}[kind](payload['spec'])
    elif kind=='demo':
        result=datasets.make_demo()
    elif kind=='join': result=datasets.join(JoinSpec(**payload['spec']))
    elif kind=='pivot': result=datasets.pivot(payload['identifier'],PivotSpec(**payload['spec']))
    elif kind in {'chart','query'}:
        result=datasets.chart(payload['identifier'],ChartRequest(**payload['spec'])) if kind=='chart' else datasets.query(payload['identifier'],TableQuery(**payload['spec']))
        if kind=='query':
            from ..features.tables.wire import table_response
            result=table_response(result)
        return {'value':result}
    elif kind=='analysis':
        from ..analysis import AnalysisConfig
        return {'analysis':datasets.analyze(payload['identifier'],AnalysisConfig(**payload['spec']),filters=[CrossFilter(**f) for f in payload.get('filters',[])])}
    elif kind=='predict':
        from .. import models
        result=models.predict(payload['model_id'],payload['identifier'])
    elif kind=='export':
        path,name=datasets.export(payload['identifier'],payload['format'])
        try: return {'export':{'object':blobs.put(path,'exports'),'filename':name}}
        finally: path.unlink(missing_ok=True)
    else: raise HTTPException(422,'지원하지 않는 작업입니다.')
    return {'dataset_id':result['id']}
