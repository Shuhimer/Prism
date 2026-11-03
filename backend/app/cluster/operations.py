"""Allowlisted portable job payloads; never deserialize Python callables from a broker."""
from fastapi import HTTPException


def execute(kind,payload):
    from .. import storage
    with storage.pin_scope(payload.get('_dataset_pins')):
        return _execute(kind,payload)


def _execute(kind,payload):
    from .. import accounts
    accounts.assert_active()
    from .. import storage,execution,relational,imports,exports
    from ..query_models import JoinSpec,PivotSpec,TableQuery,CrossFilter
    from ..charts import ChartConfig
    from . import blobs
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
    if kind in {'agent_chat','agent_metadata','agent_insight'}:
        from ..agent import dispatch
        return {'value':dispatch(kind,payload)}
    if kind=='upload': result=imports.ingest(payload['filename'],blobs.local(payload['input_object']),False)
    elif kind in {'connector_postgres','connector_s3','connector_sql','connector_object','connector_jdbc','connector_table'}:
        from .. import connectors, lake_connectors
        result={'connector_postgres':connectors.import_postgres,'connector_s3':connectors.import_s3,'connector_sql':connectors.import_relational,'connector_object':connectors.import_object,'connector_jdbc':connectors.import_jdbc,'connector_table':lake_connectors.import_table}[kind](payload['spec'])
    elif kind=='demo':
        from ..main import make_demo
        result=make_demo()
    elif kind=='join': result=relational.create_join(JoinSpec(**payload['spec']))
    elif kind=='pivot': result=relational.create_pivot(payload['identifier'],PivotSpec(**payload['spec']))
    elif kind in {'chart','query'}:
        result=execution.chart(payload['identifier'],ChartConfig(**payload['spec'])) if kind=='chart' else execution.query(payload['identifier'],TableQuery(**payload['spec']))
        return {'value':result}
    elif kind=='analysis':
        from ..analysis import AnalysisConfig
        from .. import sql_analysis
        return {'analysis':sql_analysis.run(payload['identifier'],AnalysisConfig(**payload['spec']),filters=[CrossFilter(**f) for f in payload.get('filters',[])])}
    elif kind=='predict':
        from .. import models
        result=models.predict(payload['model_id'],payload['identifier'])
    elif kind=='export':
        path,name=exports.export(payload['identifier'],payload['format'])
        try: return {'export':{'object':blobs.put(path,'exports'),'filename':name}}
        finally: path.unlink(missing_ok=True)
    else: raise HTTPException(422,'지원하지 않는 작업입니다.')
    return {'dataset_id':result['id']}
