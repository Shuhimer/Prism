"""Version-pinned preparation recipes; bounded previews and immutable outputs."""
from contextlib import ExitStack
import ast
import hashlib
import json
import math
from typing import Literal
from uuid import uuid4
import polars as pl
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from . import storage, jobs, polars_engine as pe
from .cluster.context import enabled

router = APIRouter(prefix='/api', tags=['preparation'])
TYPES = {'string': pl.String, 'integer': pl.Int64, 'float': pl.Float64, 'boolean': pl.Boolean, 'date': pl.Date, 'datetime': pl.Datetime('us')}


@router.get('/preparation/capabilities')
def capabilities():
    from .python_preparation import configuration
    return {'gui':True,'python':configuration()['enabled'],'preview_input_rows':1000,'preview_output_rows':100,'preview_columns':50}


class Step(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: Literal['calculate', 'replace', 'trim', 'lower', 'upper', 'fill_null', 'cast', 'rename', 'drop', 'filter', 'unique']
    column: str = Field(default='', max_length=512)
    output: str = Field(default='', max_length=512)
    expression: str = Field(default='', max_length=4000)
    find: str = Field(default='', max_length=1000)
    replacement: str = Field(default='', max_length=1000)
    value: str | float | int | bool | None = None
    dtype: Literal['string','integer','float','boolean','date','datetime'] = 'string'
    overwrite: bool = False


class Node(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(default='전처리', min_length=1, max_length=120)
    mode: Literal['gui','python'] = 'gui'
    steps: list[Step] = Field(default_factory=list, max_length=50)
    code: str = Field(default='', max_length=32000)
    timeout_seconds: int = Field(default=60, ge=1, le=3600)


class Recipe(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=120)
    mode: Literal['gui','python','workflow'] = 'gui'
    nodes: list[Node] = Field(default_factory=list, max_length=20)
    steps: list[Step] = Field(default_factory=list, max_length=50)
    code: str = Field(default='', max_length=32000)
    expected_version: str = Field(min_length=1, max_length=128)
    timeout_seconds: int = Field(default=60, ge=1, le=3600)
    preview_columns: list[str] = Field(default_factory=list, max_length=50)


def expression(text, names):
    """Parse column arithmetic, never eval user expressions in Python."""
    try: tree = ast.parse(text, mode='eval')
    except (SyntaxError, ValueError, RecursionError): raise HTTPException(422, '수식 구문을 확인하세요. 예: col("매출") - col("비용")') from None
    if len(list(ast.walk(tree))) > 300: raise HTTPException(422, '수식이 너무 복잡합니다.')
    def visit(node, depth=0):
        if depth > 30: raise HTTPException(422, '수식 중첩이 너무 깊습니다.')
        child = lambda n: visit(n, depth+1)
        if isinstance(node, ast.Constant) and (node.value is None or type(node.value) in (str,int,float,bool)):
            if isinstance(node.value,str) and len(node.value)>1000: raise HTTPException(422,'문자열 상수가 너무 깁니다.')
            if type(node.value) in (int,float) and (abs(node.value)>1e100 or not math.isfinite(node.value)): raise HTTPException(422,'수치 상수 범위를 초과했습니다.')
            if type(node.value) is int and abs(node.value)>2**63-1: raise HTTPException(422,'정수 상수는 64비트 범위여야 합니다. 실수는 지수 표기를 사용하세요.')
            return pl.lit(node.value)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id=='col' and not node.keywords and len(node.args)==1:
            name=node.args[0]
            if not isinstance(name,ast.Constant) or not isinstance(name.value,str) or name.value not in names: raise HTTPException(422,'수식의 컬럼 이름을 확인하세요.')
            return pl.col(name.value)
        if isinstance(node, ast.UnaryOp):
            val=child(node.operand)
            if isinstance(node.op,ast.USub): return -val
            if isinstance(node.op,ast.UAdd): return val
            if isinstance(node.op,(ast.Invert,ast.Not)): return ~val
        if isinstance(node, ast.BinOp):
            a,b=child(node.left),child(node.right)
            if isinstance(node.op,ast.Add): return a+b
            if isinstance(node.op,ast.Sub): return a-b
            if isinstance(node.op,ast.Mult): return a*b
            if isinstance(node.op,ast.Div): return pl.when(b!=0).then(a/b).otherwise(None)
            if isinstance(node.op,ast.Mod): return pl.when(b!=0).then(a%b).otherwise(None)
            if isinstance(node.op,ast.BitAnd): return a&b
            if isinstance(node.op,ast.BitOr): return a|b
        if isinstance(node,ast.Compare) and len(node.ops)==1:
            a,b=child(node.left),child(node.comparators[0]); op=node.ops[0]
            if isinstance(op,ast.Eq): return a==b
            if isinstance(op,ast.NotEq): return a!=b
            if isinstance(op,ast.Lt): return a<b
            if isinstance(op,ast.LtE): return a<=b
            if isinstance(op,ast.Gt): return a>b
            if isinstance(op,ast.GtE): return a>=b
        raise HTTPException(422,'지원하지 않는 수식입니다. col(), 상수, 사칙연산·비교·&·|를 사용하세요.')
    return visit(tree.body)


def gui_plan(frame, steps):
    if not steps: raise HTTPException(422,'전처리 단계를 하나 이상 추가하세요.')
    for index, step in enumerate(steps):
        try:
            names=frame.collect_schema().names()
            if step.kind not in {'calculate','filter'} and step.column not in names: raise HTTPException(422,f'컬럼이 없습니다: {step.column}')
            if step.kind=='drop': frame=frame.drop(step.column)
            elif step.kind=='unique': frame=frame.unique(subset=[step.column],keep='first',maintain_order=True)
            elif step.kind=='filter': frame=frame.filter(expression(step.expression,names))
            else:
                target=step.output.strip() or ('' if step.kind in {'calculate','rename'} else step.column)
                if not target: raise HTTPException(422,'결과 컬럼 이름을 입력하세요.')
                if target in names and (step.kind=='calculate' or target!=step.column) and not step.overwrite: raise HTTPException(422,'이미 있는 결과 컬럼입니다. 덮어쓰기를 선택하거나 새 이름을 사용하세요.')
                if step.kind=='rename':
                    if target!=step.column and target in names: raise HTTPException(422,'이름 변경 대상 컬럼이 이미 있습니다.')
                    frame=frame.rename({step.column:target})
                else:
                    value=pl.col(step.column) if step.kind!='calculate' else expression(step.expression,names)
                    if step.kind=='replace':
                        if not step.find: raise HTTPException(422,'찾을 문자열을 입력하세요.')
                        value=value.str.replace_all(step.find,step.replacement,literal=True)
                    elif step.kind=='trim': value=value.str.strip_chars()
                    elif step.kind=='lower': value=value.str.to_lowercase()
                    elif step.kind=='upper': value=value.str.to_uppercase()
                    elif step.kind=='fill_null': value=value.fill_null(pl.lit(step.value).cast(frame.collect_schema()[step.column],strict=True))
                    elif step.kind=='cast':
                        source_type=frame.collect_schema()[step.column]
                        if source_type==pl.String and step.dtype=='date': value=value.str.to_date(strict=True)
                        elif source_type==pl.String and step.dtype=='datetime': value=value.str.to_datetime(strict=True)
                        elif source_type==pl.String and step.dtype=='boolean': value=value.str.to_lowercase().replace_strict({'true':True,'false':False,'1':True,'0':False},return_dtype=pl.Boolean)
                        else: value=value.cast(TYPES[step.dtype],strict=True)
                    frame=frame.with_columns(value.alias(target))
            if not frame.collect_schema().names(): raise HTTPException(422,'최소 한 컬럼이 필요합니다.')
        except HTTPException as exc: raise HTTPException(exc.status_code,f'{index+1}단계: {exc.detail}') from None
        except pl.exceptions.PolarsError: raise HTTPException(422,f'{index+1}단계: 컬럼 자료형과 수식을 확인하세요.') from None
    return frame


def validate_source(identifier, spec):
    storage.get(identifier)
    physical=storage.resolve_identifier(identifier)
    if physical!=spec.expected_version: raise HTTPException(409,'원본 버전이 변경되었습니다. 원본을 다시 선택하고 미리보기를 갱신하세요.')
    return physical


@storage.pinned_entry
def run(identifier, request, preview=False):
    spec=Recipe.model_validate(request)
    physical=validate_source(identifier,spec)
    try:
        with ExitStack() as stack:
            frame=pe.source(identifier)
            if preview: frame=frame.head(1000)
            nodes=spec.nodes if spec.mode=='workflow' else [Node(mode=spec.mode,steps=spec.steps,code=spec.code,timeout_seconds=spec.timeout_seconds)]
            if not nodes: raise HTTPException(422,'워크플로우에 노드를 하나 이상 추가하세요.')
            for index,node in enumerate(nodes):
                try:
                    if node.mode=='python':
                        from .python_preparation import python_frame
                        frame=stack.enter_context(python_frame(frame,node,preview))
                    else: frame=gui_plan(frame,node.steps)
                except HTTPException as exc:
                    raise HTTPException(exc.status_code,f'노드 {index+1} ({node.name}): {exc.detail}') from None
            return finish_frame(identifier,physical,spec,frame,preview)
    except pl.exceptions.PolarsError: raise HTTPException(422,'전처리를 완료하지 못했습니다. 전체 데이터의 자료형과 변환 값을 확인하세요. 원본은 유지됩니다.') from None


def finish_frame(identifier,physical,spec,frame,preview):
    if preview:
        schema=frame.collect_schema()
        original=pe.source(identifier).collect_schema().names()
        preferred=[c for c in schema.names() if c not in original]
        names=preview_names(schema,spec.preview_columns,preferred)
        return {'columns':names,'rows':pe.rows(frame.select(names).head(100)),
                'schema':[{'name':k,'dtype':str(v)} for k,v in schema.items()],
                'source_version':physical,'sampled':True,'input_limit':1000,'row_limit':100,'column_limit':50}
    folder=storage.catalog_path().parent/'files';folder.mkdir(parents=True,exist_ok=True)
    path=folder/(uuid4().hex+'.parquet')
    try:
        if not pe.SLOTS.acquire(timeout=120): raise HTTPException(503,'전처리 대기열이 가득 찼습니다.')
        try: frame.sink_parquet(path,compression='zstd',engine='streaming')
        finally: pe.SLOTS.release()
        return register_output(identifier,physical,spec,path)
    except BaseException: path.unlink(missing_ok=True);raise


def preview_names(schema, requested, preferred=()):
    if requested:
        if len(set(requested))!=len(requested) or any(c not in schema for c in requested): raise HTTPException(422,'미리보기 컬럼을 확인하세요.')
        return requested
    return list(dict.fromkeys([c for c in preferred if c in schema]+schema.names()))[:50]


def register_output(identifier,physical,spec,path):
    recipe=spec.model_dump(); digest=hashlib.sha256(json.dumps(recipe,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    definition={'kind':'file','path':str(path.relative_to(storage.catalog_path().parent)),
                'preparation':{'source_id':identifier,'source_version':physical,'recipe':recipe,'sha256':digest,'engine':'polars','polars_version':pl.__version__},
                'pinned_dependencies':[{'dataset_id':identifier,'version_id':physical}]}
    storage.authorize_payload({'identifier':identifier})
    if spec.mode=='python' or any(n.mode=='python' for n in spec.nodes):
        from .python_preparation import configuration
        definition['preparation']['runner_image']=configuration()['image']
    return storage.register(spec.name,definition)


@router.post('/datasets/{identifier}/prepare')
def submit(identifier: str, spec: Recipe, preview: bool=False, idempotency_key: str|None=Header(default=None)):
    validate_source(identifier,spec)
    if spec.mode=='python' or any(n.mode=='python' for n in spec.nodes):
        from .python_preparation import require_enabled
        require_enabled()
    kind='prepare_preview' if preview else 'prepare'
    if enabled():
        from .main import enqueue
        return enqueue(kind,{'identifier':identifier,'spec':spec.model_dump()},idempotency_key)
    return JSONResponse(jobs.submit(kind,run,identifier,spec.model_dump(),preview),status_code=202)
