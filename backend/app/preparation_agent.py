"""Draft-only agent controls for preparation and source-aware SQL advice."""
import os
import re
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,model_validator
from fastapi import HTTPException
from . import storage,preparation

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid')

class PreparationContext(Strict):
    recipe: preparation.Recipe
    selected_node: str = Field(default='',max_length=128)
    @model_validator(mode='after')
    def bounded(self):
        if len(self.model_dump_json())>64000:raise ValueError('전처리 화면 맥락은 64,000자 이하여야 합니다.')
        return self

class Sources(Strict):
    dataset_ids: list[str] = Field(min_length=1,max_length=40)

class PreparationProposal(Strict):
    type: Literal['preparation','sql_tuning']
    title: str = Field(min_length=1,max_length=120)
    reason: str = Field(max_length=2000)
    dataset_id: str = Field(min_length=1,max_length=128)
    recipe: preparation.Recipe | None = None
    sql: str = Field(default='',max_length=32000)
    dataset_ids: list[str] = Field(default_factory=list,max_length=40)
    notes: list[str] = Field(default_factory=list,max_length=12)


def sql_sources(ids):
    from . import connectors,managed_sources
    results=[]
    for identifier in dict.fromkeys(ids):
        dataset=storage.get(identifier)
        source=dataset.get('managed_source')
        if not source:
            results.append({'dataset_id':identifier,'sql_source':False,'reason':'SQL 연결 계보가 없는 스냅샷입니다. 연결을 추정하지 마세요.'});continue
        state=managed_sources.detail(identifier)
        entry=managed_sources.authorize(state)
        # Never expose a DSN, URL, username, secret or environment variable name.
        results.append({'dataset_id':identifier,'sql_source':True,'database_group':managed_sources.resource(entry),
                        'dialect':entry['kind'],'table':state['table'],'sql':state.get('sql'),'parameters':state.get('parameters',{}),'timezone':state.get('timezone','UTC'),'version_id':storage.resolve_identifier(identifier),
                        'columns':[c['name'] for c in dataset['columns'][:350]],'columns_truncated':len(dataset['columns'])>350})
    groups={r['database_group'] for r in results if r['sql_source']}
    return {'sources':results,'same_database':bool(results) and all(r['sql_source'] for r in results) and len(groups)==1,
            'limitations':'No live SQL, indexes, EXPLAIN or performance measurements are retrieved. Same database is based on administrator-configured source identity.'}


def validate_proposal(args,context):
    from .agent import _ACTIVE_MODEL
    if not context or context.page!='preparation' or not context.preparation or args.dataset_id!=context.dataset_id:
        raise ValueError('현재 전처리 화면에서만 적용할 수 있습니다.')
    encoded=args.model_dump_json()
    active=_ACTIVE_MODEL.get() or {}
    if any(secret and secret in encoded for secret in (active.get('api_key'),active.get('base_url'),os.environ.get('PRISM_AI_API_KEY'),os.environ.get('PRISM_AI_BASE_URL'))):raise ValueError('Sensitive output rejected')
    current=context.preparation.recipe
    preparation.validate_source(args.dataset_id,current)
    preparation.validate_graph_sources(current)
    allowed={args.dataset_id}|{n.dataset_id for n in current.graph if n.mode=='source'}
    if args.type=='preparation':
        if not args.recipe or args.recipe.mode!='dag':raise ValueError('DAG 설정이 필요합니다.')
        if args.recipe.expected_version!=current.expected_version:raise ValueError('원본 버전이 변경되었습니다.')
        if any(n.dataset_id not in allowed for n in args.recipe.graph if n.mode=='source'):raise ValueError('현재 그래프의 소스만 사용할 수 있습니다.')
        preparation.validate_graph_sources(args.recipe)
        result=args.model_dump()
        result['validation']='구조·소스 접근만 검증했습니다. GUI 수식 및 Python 코드는 미리보기로 검증하세요.'
    else:
        if not args.dataset_ids or not set(args.dataset_ids)<=allowed:raise ValueError('현재 그래프의 SQL 소스를 선택하세요.')
        info=sql_sources(args.dataset_ids)
        if not info['same_database']:raise ValueError('동일 DB로 확인된 SQL 소스만 통합 SQL을 제안할 수 있습니다.')
        # This is deliberately conservative draft screening, not an execution sandbox.
        candidate=re.sub(r'/\*.*?\*/|--[^\n]*',' ',args.sql,flags=re.S).strip()
        if not re.match(r'^(SELECT|WITH)\b',candidate,re.I) or re.search(r'\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|CALL|EXEC|COPY|INTO|MERGE)\b',candidate,re.I):
            raise ValueError('조회용 SQL 초안만 제안할 수 있습니다.')
        result=args.model_dump();result['sql_sources']=info
        result['validation']='실행·EXPLAIN·성능 비교를 수행하지 않은 SQL 초안입니다. DB 환경에서 검토하세요.'
    result['charts']=[]
    return result
