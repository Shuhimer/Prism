"""Choose matched binary columns with native state identity, never cast labels."""
import json
from ... import engine as e
from .categorical import _key
from .mcnemar import _token


def refine(identifier,request,profile,result):
    if request.method!='mcnemar':return result
    columns={column['name']:column for column in profile['columns']}
    positive=request.positive_category
    try:kind=json.loads(positive)[0] if positive else None
    except (ValueError,TypeError,IndexError,KeyError):kind='invalid'
    def typed(column):
        dtype=column['dtype'].strip().upper()
        return 'number' if column['numeric'] else 'boolean' if dtype in {'BOOL','BOOLEAN'} else 'string'
    for candidate in result['candidates']:
        if candidate['eligible'] and kind is not None and typed(columns[candidate['column']])!=kind:
            candidate['eligible']=False;candidate['reasons'].insert(0,'positive_state_type_mismatch')
    result['candidates'].sort(key=lambda item:(not item['eligible'],-item['score'],item['column']))
    eligible=[item for item in result['candidates'] if item['eligible']]
    preferred=list(request.features) if len(request.features)==2 and len(set(request.features))==2 else []
    reserved=[item for item in eligible if item['column'] in preferred]
    reserved_names={item['column'] for item in reserved}
    choices=[item for item in eligible if item['column'] not in reserved_names][:60-len(reserved)]+reserved
    positions={item['column']:i for i,item in enumerate(eligible)}
    choices.sort(key=lambda item:positions[item['column']])
    if len(choices)<2:
        result['selected']=[]
        result['warnings'].append('Choose two matched columns compatible with the selected typed positive state.')
        return result
    expressions=[]
    for index,candidate in enumerate(choices):
        name=candidate['column'];col=columns[name];value=e.ident(name)
        valid=f'{e.finite(name)} IS NOT NULL' if col['numeric'] else f'{value} IS NOT NULL'
        expressions.extend([f'min({value}) FILTER (WHERE {valid}) AS lo{index}',f'max({value}) FILTER (WHERE {valid}) AS hi{index}'])
        # Cardinality from a full native profile is exact on small datasets. On
        # approximate profiles verify it rather than treating Float64 codes as labels.
        expressions.append(f'count(DISTINCT {value}) FILTER (WHERE {valid}) AS n{index}' if candidate['unique_approximate'] else f'{int(col["unique"])} AS n{index}')
    from .preflight import scan
    with e.session() as connection:
        bounds=scan(connection,f'SELECT {",".join(expressions)} FROM ({e.source(identifier)}) AS category_candidates')[0]
    states=[]
    for index,candidate in enumerate(choices):
        keys={key for value in (bounds[f'lo{index}'],bounds[f'hi{index}']) if (key:=_key(value)) is not None}
        states.append(keys if 0<int(bounds[f'n{index}'])<=2 else set())
    selected=[]
    indices={item['column']:i for i,item in enumerate(choices)}
    pairs=[]
    if len(preferred)==2 and all(name in indices for name in preferred):
        pairs.append((indices[preferred[0]],indices[preferred[1]]))
    pairs.extend((i,j) for i in range(len(states)) for j in range(i+1,len(states)))
    for i,j in pairs:
        left,right=states[i],states[j];union=left|right
        if not left or not right or len(union)!=2 or len({key[0] for key in union})!=1:continue
        tokens={_token(key) for key in union}
        if positive and positive not in tokens:continue
        selected=[choices[i]['column'],choices[j]['column']];break
    result['selected']=selected
    result['categorical_screening']={'checked_columns':len(choices),'column_limit':60,
        'basis':'Full-source native category bounds for highest-ranked candidates; selected columns share two typed states. Pairwise completeness and matching still require preflight.'}
    if not selected:result['warnings'].append('No compatible matched pair was found among the checked candidates. Check positive state/coding or choose columns manually.')
    result['basis']+=' McNemar selection preserves native numeric/boolean/text state identity and the selected positive token; it never remaps states. An existing compatible ordered pair is preserved; statistical metadata cannot infer before/after roles.'
    return result
