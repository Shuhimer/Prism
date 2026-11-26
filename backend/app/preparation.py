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
from pydantic import BaseModel, ConfigDict, Field, model_validator
from . import storage, jobs, polars_engine as pe
from .cluster.context import enabled
from .features.datasets.preparation_cleaning import present, treat_outliers

router = APIRouter(prefix='/api', tags=['preparation'])
TYPES = {'string': pl.String, 'integer': pl.Int64, 'float': pl.Float64, 'boolean': pl.Boolean, 'date': pl.Date, 'datetime': pl.Datetime('us')}


@router.get('/preparation/capabilities')
def capabilities():
    from .python_preparation import configuration
    return {'gui':True,'python':configuration()['enabled'],'preview_input_rows':1000,'preview_output_rows':100,'preview_columns':50}


class Step(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: Literal['calculate', 'replace', 'trim', 'lower', 'upper', 'fill_null', 'drop_missing', 'outliers_to_null', 'fill_median', 'fill_mean', 'fill_missing', 'treat_outliers', 'sort_asc', 'sort_desc', 'infer', 'infer_all', 'cast', 'rename', 'drop', 'filter', 'unique']
    column: str = Field(default='', max_length=512)
    output: str = Field(default='', max_length=512)
    expression: str = Field(default='', max_length=4000)
    find: str = Field(default='', max_length=1000)
    replacement: str = Field(default='', max_length=1000)
    value: str | float | int | bool | None = None
    dtype: Literal['string','integer','float','boolean','date','datetime'] = 'string'
    date_format: str = Field(default='', max_length=120)
    overwrite: bool = False
    outlier_method: Literal['iqr','zscore','mad','percentile'] = 'iqr'
    outlier_action: Literal['missing','remove','clip','median'] = 'missing'
    outlier_limit: float = Field(default_factory=lambda data: {'iqr':1.5,'zscore':3.,'mad':3.5,'percentile':1.}[data['outlier_method']], gt=0, allow_inf_nan=False)


class Node(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(default='전처리', min_length=1, max_length=120)
    mode: Literal['gui','python'] = 'gui'
    steps: list[Step] = Field(default_factory=list, max_length=50)
    code: str = Field(default='', max_length=32000)
    timeout_seconds: int = Field(default=60, ge=1, le=3600)


class GraphNode(Node):
    mode: Literal['gui','python','source','join','concat'] = 'gui'
    id: str = Field(min_length=1, max_length=128, pattern=r'^[a-zA-Z0-9_-]+$')
    right_parent: str = Field(default='source', max_length=128)
    dataset_id: str = Field(default='', max_length=128, exclude_if=lambda value: not value)
    source_version: str = Field(default='', max_length=128)
    left_keys: list[str] = Field(default_factory=list, max_length=20)
    right_keys: list[str] = Field(default_factory=list, max_length=20)
    join_how: Literal['inner','left','right','full','semi','anti'] = 'left'
    join_validation: Literal['1:1','1:m','m:1','m:m'] = 'm:1'
    concat_how: Literal['matching','union'] = 'matching'
    parent: str = Field(default='source', min_length=1, max_length=128)
    output_name: str = Field(default='', max_length=120)
    x: float = Field(default=0, ge=-100000, le=100000, allow_inf_nan=False)
    y: float = Field(default=0, ge=-100000, le=100000, allow_inf_nan=False)


def graph_path(graph, target):
    lookup={node.id:node for node in graph}
    if len(lookup)!=len(graph) or 'source' in lookup: raise ValueError('노드 ID가 중복되거나 예약된 ID입니다.')
    def visit(current, seen, done, ordered):
        if current=='source' or current in done: return
        if current in seen: raise ValueError('순환 연결은 허용하지 않습니다.')
        if current not in lookup: raise ValueError('연결된 입력 노드를 찾을 수 없습니다.')
        node=lookup[current];seen.add(current)
        if node.mode!='source':
            visit(node.parent,seen,done,ordered)
            if node.mode in {'join','concat'}: visit(node.right_parent,seen,done,ordered)
        seen.remove(current);done.add(current);ordered.append(node)
    done=set()
    for node in graph: visit(node.id,set(),done,[])
    if target not in lookup: raise ValueError('실행할 노드를 선택하세요.')
    ordered=[];visit(target,set(),set(),ordered)
    return ordered


class Recipe(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=120)
    mode: Literal['gui','python','workflow','dag'] = 'gui'
    graph: list[GraphNode] = Field(default_factory=list, max_length=40)
    target: str = Field(default='', max_length=128)
    nodes: list[Node] = Field(default_factory=list, max_length=20)
    steps: list[Step] = Field(default_factory=list, max_length=50)
    code: str = Field(default='', max_length=32000)
    expected_version: str = Field(min_length=1, max_length=128)
    timeout_seconds: int = Field(default=60, ge=1, le=3600)
    preview_columns: list[str] = Field(default_factory=list, max_length=50)

    @model_validator(mode='after')
    def validate_graph(self):
        if self.mode=='dag': graph_path(self.graph,self.target)
        return self


def execution_nodes(spec):
    if spec.mode=='dag': return graph_path(spec.graph,spec.target)
    if spec.mode=='workflow': return spec.nodes
    return [Node(mode=spec.mode,steps=spec.steps,code=spec.code,timeout_seconds=spec.timeout_seconds)]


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


def gui_plan(frame, steps, *, original=None):
    if not steps: raise HTTPException(422,'전처리 단계를 하나 이상 추가하세요.')
    for index, step in enumerate(steps):
        try:
            names=[n for n in frame.collect_schema().names() if n!=original]
            if step.kind not in {'calculate','filter','infer_all'} and step.column not in names: raise HTTPException(422,f'컬럼이 없습니다: {step.column}')
            if step.kind in {'infer','infer_all'}:
                from .features.datasets.inference import infer_plan
                frame=infer_plan(frame,None if step.kind=='infer_all' else [step.column])
            elif step.kind=='drop': frame=frame.drop(step.column)
            elif step.kind=='drop_missing':
                col = pl.col(step.column)
                dtype = frame.collect_schema()[step.column]
                frame = frame.filter(present(col,dtype))
            elif step.kind=='treat_outliers':
                frame = treat_outliers(frame,step)
            elif step.kind=='outliers_to_null':
                if not frame.collect_schema()[step.column].is_numeric():
                    raise HTTPException(422, 'IQR 이상치 처리는 수치형 컬럼을 선택하세요.')
                col = pl.col(step.column)
                finite = col.filter(col.is_finite())
                low = finite.quantile(0.25, interpolation='linear')
                high = finite.quantile(0.75, interpolation='linear')
                spread = high - low
                outside = (col < low - 1.5 * spread) | (col > high + 1.5 * spread)
                exclude = ~col.is_finite() | ((finite.count() >= 4) & (spread > 0) & outside)
                frame = frame.with_columns(pl.when(exclude).then(None).otherwise(col).alias(step.column))
            elif step.kind in {'fill_median','fill_mean'}:
                dtype=frame.collect_schema()[step.column]
                if not dtype.is_numeric():
                    raise HTTPException(422, '평균·중앙값 대치는 수치형 컬럼을 선택하세요.')
                col=pl.col(step.column)
                finite=col.is_finite()
                if dtype in {pl.Int64,pl.UInt64}:
                    # These statistics are Float64. Check only wide integers,
                    # and combine the missing/precision probes into one scan.
                    limit=9_007_199_254_740_992
                    unsafe=(col>limit) if dtype==pl.UInt64 else ((col>limit)|(col < -limit))
                    flags=frame.select(
                        (~finite).fill_null(True).any().alias('_needs_fill'),
                        unsafe.fill_null(False).any().alias('_unsafe_integer'),
                    ).collect().row(0,named=True)
                    if not flags['_needs_fill']: continue
                    if flags['_unsafe_integer']:
                        raise HTTPException(422, '평균·중앙값 대치가 Float64에서 정밀도 손실을 일으킬 수 있는 큰 정수 값을 포함합니다. 정밀도를 보존할 자료형으로 명시적으로 변환한 뒤 다시 시도하세요.')
                values=col.filter(finite)
                stat=values.median() if step.kind=='fill_median' else values.mean()
                frame=frame.with_columns(pl.when(finite).then(col).otherwise(stat).alias(step.column))
            elif step.kind in {'sort_asc','sort_desc'}:
                frame=frame.sort(step.column,descending=step.kind=='sort_desc',nulls_last=True,maintain_order=True)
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
                    elif step.kind=='fill_missing':
                        dtype=frame.collect_schema()[step.column]
                        if step.value is None: raise HTTPException(422,'채울 값을 입력하세요.')
                        value=pl.when(present(value,dtype)).then(value).otherwise(pl.lit(step.value).cast(dtype,strict=True))
                    elif step.kind=='fill_null':
                        if step.value is None: raise HTTPException(422,'채울 값을 입력하세요.')
                        value=value.fill_null(pl.lit(step.value).cast(frame.collect_schema()[step.column],strict=True))
                    elif step.kind=='cast':
                        source_type=frame.collect_schema()[step.column]
                        if step.dtype in {'date','datetime'} and not source_type.is_temporal():
                            text=value.cast(pl.String).str.strip_chars()
                            if not step.date_format:
                                # Compact calendar values are not epoch offsets, even in numeric columns.
                                compact_time=text.str.contains(r'^\d{14}$')
                                text=text.str.replace(r'^(\d{4})(\d{2})(\d{2})$', '${1}-${2}-${3}')
                                text=text.str.replace(r'^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})$', '${1}-${2}-${3}T${4}:${5}:${6}')
                                if step.dtype=='date':
                                    calendar=pl.when(compact_time).then(text).otherwise(None).str.to_datetime(format='%Y-%m-%dT%H:%M:%S',strict=True).dt.strftime('%Y-%m-%d')
                                    text=pl.when(compact_time).then(calendar).otherwise(text)
                            if step.dtype=='date': value=text.str.to_date(format=step.date_format or None,strict=True)
                            else: value=text.str.to_datetime(format=step.date_format or None,strict=True)
                        elif step.dtype in {'date','datetime'}: value=value.cast(TYPES[step.dtype],strict=True)
                        elif source_type==pl.String and step.dtype=='boolean': value=value.str.to_lowercase().replace_strict({'true':True,'false':False,'1':True,'0':False},return_dtype=pl.Boolean)
                        else: value=value.cast(TYPES[step.dtype],strict=True)
                    frame=frame.with_columns(value.alias(target))
            if not any(n!=original for n in frame.collect_schema().names()): raise HTTPException(422,'최소 한 컬럼이 필요합니다.')
        except HTTPException as exc: raise HTTPException(exc.status_code,f'{index+1}단계: {exc.detail}') from None
        except pl.exceptions.PolarsError: raise HTTPException(422,f'{index+1}단계: 컬럼 자료형과 수식을 확인하세요.') from None
    return frame


def validate_source(identifier, spec):
    storage.get(identifier)
    physical=storage.resolve_identifier(identifier)
    if physical!=spec.expected_version: raise HTTPException(409,'원본 버전이 변경되었습니다. 원본을 다시 선택하고 미리보기를 갱신하세요.')
    return physical


def validate_graph_sources(spec):
    if spec.mode!='dag': return
    for node in spec.graph:
        if node.mode=='source':
            if not node.dataset_id or not node.source_version: raise HTTPException(422,f'{node.name}: 소스 데이터셋을 선택하세요.')
            storage.get(node.dataset_id)
            if storage.resolve_identifier(node.dataset_id)!=node.source_version:
                raise HTTPException(409,f'{node.name}: 소스 버전이 변경되었습니다. 소스 정보를 새로고침하세요.')


def merge_frames(node,left,right):
    if node.mode=='concat':
        if node.concat_how=='matching':
            names=left.collect_schema().names()
            if set(names)!=set(right.collect_schema().names()): raise HTTPException(422,'Concat 컬럼이 다릅니다. 모든 컬럼 합집합 방식을 선택하거나 컬럼을 맞추세요.')
            return pl.concat([left,right.select(names)],how='vertical_relaxed')
        return pl.concat([left,right],how='diagonal_relaxed')
    if not node.left_keys or len(node.left_keys)!=len(node.right_keys): raise HTTPException(422,'좌우 Join 키를 같은 개수로 지정하세요.')
    if len(set(node.left_keys))!=len(node.left_keys) or len(set(node.right_keys))!=len(node.right_keys): raise HTTPException(422,'Join 키가 중복되었습니다.')
    # Polars cannot apply native cardinality validation to right/semi/anti
    # joins. Keep the declared relationship by validating their non-null keys.
    validation=node.join_validation
    if node.join_how in {'right','semi','anti'}:
        from .features.datasets.preparation_join import validate_keys
        validate_keys(node,left,right)
        validation='m:m'
    return left.join(right,left_on=node.left_keys,right_on=node.right_keys,how=node.join_how,
                     validate=validation,suffix='_right',coalesce=False,nulls_equal=False)


@storage.pinned_entry
def run(identifier, request, preview=False):
    spec=Recipe.model_validate(request)
    physical=validate_source(identifier,spec)
    validate_graph_sources(spec)
    try:
        with ExitStack() as stack:
            frame=pe.source(identifier)
            if preview: frame=frame.head(1000)
            frames={'source':frame}
            nodes=execution_nodes(spec)
            if not nodes: raise HTTPException(422,'워크플로우에 노드를 하나 이상 추가하세요.')
            original=None
            for index,node in enumerate(nodes):
                try:
                    if spec.mode=='dag':
                        if node.mode=='source':
                            frame=pe.source(node.dataset_id)
                            if preview: frame=frame.head(1000)
                        else: frame=frames[node.parent]
                    if preview and index==len(nodes)-1:
                        before=frame
                        if node.mode=='gui':
                            # Keep native input values on their own row through filters,
                            # reordering and deduplication. The internal struct is never published.
                            original=uuid4().hex
                            frame=frame.with_columns(pl.struct(pl.all()).alias(original))
                    if node.mode in {'join','concat'}: frame=merge_frames(node,frame,frames[node.right_parent])
                    elif node.mode=='python':
                        from .python_preparation import python_frame
                        frame=stack.enter_context(python_frame(frame,node,preview))
                    elif node.mode=='gui': frame=gui_plan(frame,node.steps,original=original)
                    if spec.mode=='dag': frames[node.id]=frame
                except pl.exceptions.PolarsError:
                    raise HTTPException(422,f'노드 {index+1} ({node.name}): 컬럼·자료형·Join 키를 확인하세요.') from None
                except HTTPException as exc:
                    raise HTTPException(exc.status_code,f'노드 {index+1} ({node.name}): {exc.detail}') from None
            result=finish_frame(identifier,physical,spec,frame,preview,original=original)
            if preview:
                target=nodes[-1]
                focus=[step.column for step in target.steps]
                for step in target.steps:
                    if step.kind in {'calculate','filter'}:
                        # The workflow already validated the expression. Prioritize its
                        # operands even when the input has hundreds of columns.
                        focus.extend(node.args[0].value for node in ast.walk(ast.parse(step.expression,mode='eval'))
                                     if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='col')
                if target.mode in {'join','concat'}:
                    focus+=target.left_keys
                    result['right_before']=preview_input(frames[target.right_parent],target.right_keys)
                result['before']=preview_input(before,[*focus,*result['columns']])
                input_names=before.collect_schema().names()
                output_names={c['name'] for c in result['schema']}
                added=output_names.difference(input_names)
                result['removed_columns']=[name for name in input_names if name not in output_names]
                if not original and added:
                    result['changed_cells']=[[name for name in result['columns'] if name in added] for _ in result['rows']]
                result['sort_applied']=any(step.kind in {'sort_asc','sort_desc'} for step in target.steps)
                result['after_count']=bounded_preview_count(frame)
            return result
    except pl.exceptions.PolarsError: raise HTTPException(422,'전처리를 완료하지 못했습니다. 전체 데이터의 자료형과 변환 값을 확인하세요. 원본은 유지됩니다.') from None


def bounded_preview_count(frame):
    # A sampled join can still expand. Only distinguish counts through 1,000.
    return pe.rows(frame.head(1001).select(pl.len().alias('n')))[0]['n']


def preview_input(frame, preferred):
    from .features.tables.wire import rows as table_rows
    names=frame.collect_schema().names()
    columns=list(dict.fromkeys(name for name in [*preferred,*names] if name in names))[:12]
    return {'columns':columns,'rows':table_rows(pe.rows(frame.select(columns).head(12),exact_decimals=True)),
            'row_count':bounded_preview_count(frame)}


def numeric_values_differ(values):
    before,after=values['before'],values['after']
    both_nan=isinstance(before,float) and isinstance(after,float) and math.isnan(before) and math.isnan(after)
    return before!=after and not both_nan


def preview_cell_changed(name, before_type, after_type, original, cast_columns):
    if before_type is None:
        return pl.lit(True)
    before=pl.col(original).struct.field(name)
    after=pl.col(name)
    if before_type==after_type:
        return after.ne_missing(before)
    if name in cast_columns or not (before_type.is_numeric() and after_type.is_numeric()):
        return pl.lit(True)
    # Compare native values without coercing large integers to rounded floats.
    return pl.struct(before.alias('before'),after.alias('after')).map_elements(numeric_values_differ,return_dtype=pl.Boolean)


def finish_frame(identifier,physical,spec,frame,preview,*,original=None):
    if preview:
        schema=(frame.drop(original) if original else frame).collect_schema()
        source_columns=pe.source(identifier).collect_schema().names()
        preferred=[c for c in schema.names() if c not in source_columns]
        target=execution_nodes(spec)[-1]
        focus=[name for step in target.steps for name in (step.output,step.column) if name]
        names=preview_names(schema,spec.preview_columns,[*focus,*preferred])
        from .features.tables.wire import rows as table_rows
        diff={}
        if original:
            fields={f.name:f.dtype for f in frame.collect_schema()[original].fields}
            cast_columns={step.output.strip() or step.column for step in target.steps if step.kind=='cast'}
            flags=[preview_cell_changed(name,fields.get(name),schema[name],original,cast_columns).alias(name) for name in names]
            selected=frame.head(100).select(*names,pl.struct(flags).alias(original))
            rows=pe.rows(selected,exact_decimals=True)
            diff['changed_cells']=[[name for name,changed in row.pop(original).items() if changed] for row in rows]
        else:
            rows=pe.rows(frame.select(names).head(100),exact_decimals=True)
        return {'columns':names,'rows':table_rows(rows),**diff,
                'schema':[{'name':k,'dtype':pe.dtype_name(v)} for k,v in schema.items()],
                'source_version':physical,'sampled':True,'input_limit':1000,'row_limit':100,'column_limit':50,
                'quality':{'version':1,'scope':'preview_sample','status':'not_full_validation',
                           'full_data_validated':False,'node_level_validation':False,'rules_evaluated':False}}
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
    if spec.mode=='dag':
        dependencies={identifier:physical}
        for node in execution_nodes(spec):
            if node.mode=='source': dependencies[node.dataset_id]=node.source_version
        definition['pinned_dependencies']=[{'dataset_id':key,'version_id':value} for key,value in dependencies.items()]
        definition['preparation']['source_versions']=list(dependencies.values())
    storage.authorize_payload({'identifier':identifier})
    for dependency in definition['pinned_dependencies']: storage.authorize_payload({'identifier':dependency['version_id']})
    if any(n.mode=='python' for n in execution_nodes(spec)):
        from .python_preparation import configuration
        definition['preparation']['runner_image']=configuration()['image']
    return storage.register(spec.name,definition)


@router.post('/datasets/{identifier}/prepare')
@storage.pinned_entry
def submit(identifier: str, spec: Recipe, preview: bool=False, idempotency_key: str|None=Header(default=None)):
    validate_source(identifier,spec)
    validate_graph_sources(spec)
    if any(n.mode=='python' for n in execution_nodes(spec)):
        from .python_preparation import require_enabled
        require_enabled()
    kind='prepare_preview' if preview else 'prepare'
    if enabled():
        from .api.jobs import enqueue
        return enqueue(kind,{'identifier':identifier,'spec':spec.model_dump()},idempotency_key)
    return JSONResponse(jobs.submit(kind,run,identifier,spec.model_dump(),preview),status_code=202)
