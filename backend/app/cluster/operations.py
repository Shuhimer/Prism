"""Allowlisted portable job payloads; never deserialize Python callables from a broker."""
from fastapi import HTTPException


def execute(kind,payload):
    from .. import storage,execution,relational,imports,exports
    from ..query_models import JoinSpec,PivotSpec,TableQuery
    from ..charts import ChartConfig
    from . import blobs
    if kind=='upload': result=imports.ingest(payload['filename'],blobs.local(payload['input_object']),False)
    elif kind in {'connector_postgres','connector_s3'}:
        from .. import connectors
        result=(connectors.import_postgres if kind=='connector_postgres' else connectors.import_s3)(payload['spec'])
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
        return {'analysis':sql_analysis.run(payload['identifier'],AnalysisConfig(**payload['spec']))}
    elif kind=='predict':
        from .. import models
        result=models.predict(payload['model_id'],payload['identifier'])
    elif kind=='export':
        path,name=exports.export(payload['identifier'],payload['format'])
        try: return {'export':{'object':blobs.put(path,'exports'),'filename':name}}
        finally: path.unlink(missing_ok=True)
    else: raise HTTPException(422,'지원하지 않는 작업입니다.')
    return {'dataset_id':result['id']}
