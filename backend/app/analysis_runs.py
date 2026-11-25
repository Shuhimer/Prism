"""Read durable analysis jobs as reusable runs without resubmitting computation."""
from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from . import jobs, storage
from .cluster.context import enabled, identity

router = APIRouter(prefix='/api/analysis-runs')


def get(identifier):
    job = jobs.get(identifier)
    if job['kind'] != 'analysis' or job['status'] != 'succeeded':
        raise HTTPException(404, '완료된 분석 실행이 없습니다.')
    result = (job.get('result') or {}).get('analysis')
    if not result:
        raise HTTPException(404, '분석 결과가 없습니다.')
    return {'id': job['id'], 'created_at': job['created_at'], 'result': result}


@router.get('')
def list_runs(dataset_id: str | None = None, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    if enabled():
        from .cluster import db
        with db.connection() as conn:
            rows = conn.execute("""SELECT id,created_at,payload,result->'analysis' AS analysis FROM prism_jobs
                WHERE workspace=%s AND kind='analysis' AND status='succeeded'
                AND (%s::text IS NULL OR payload->>'identifier'=%s)
                ORDER BY created_at DESC,id DESC LIMIT %s OFFSET %s""",
                (identity().workspace,dataset_id,dataset_id,limit,offset)).fetchall()
    else:
        import json
        with storage.connect() as conn:
            values = conn.execute("""SELECT id,created_at,result FROM jobs WHERE kind='analysis' AND status='succeeded'
                AND (? IS NULL OR json_extract(result,'$.analysis.dataset_id')=?)
                ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?""",(dataset_id,dataset_id,limit,offset)).fetchall()
        rows = [{'id': r[0], 'created_at': r[1], 'analysis': json.loads(r[2])['analysis']} for r in values]
    authorized=[]
    for row in rows:
        try:
            storage.authorize_payload(row.get('payload') or {'identifier':row['analysis'].get('dataset_id')})
            authorized.append(row)
        except HTTPException: continue
    return [{'id':row['id'], 'created_at':str(row['created_at']), 'dataset_id':row['analysis'].get('dataset_id'),
             'method':row['analysis']['method'], 'parameters':row['analysis']['parameters']} for row in authorized]


@router.get('/compare/pair')
def compare_runs(left: str, right: str):
    from .analysis_compare import compare
    return compare(get(left), get(right))


@router.get('/catalog')
def analysis_catalog(view: Literal['full', 'navigation', 'inputs'] = 'full'):
    from .features.analytics.methodology import CATEGORIES

    if view == 'navigation':
        return {'categories': CATEGORIES}
    if view == 'inputs':
        from .features.analytics.feature_policy import feature_policy
        return {'feature_policies': {method: feature_policy(method)
                                     for category in CATEGORIES for method in category['methods']}}
    from .features.analytics.catalog import catalog
    return catalog()


@router.get('/{identifier}')
def read_run(identifier: str):
    return get(identifier)


from .features.analytics.simulation import ScenarioRequest, simulate


@router.post('/{identifier}/simulate')
def simulate_run(identifier: str, body: ScenarioRequest):
    return simulate(get(identifier)['result'].get('simulation'), body)
