"""Choose matched binary columns with native state identity, never cast labels."""
import json
from fastapi import HTTPException
from ... import engine as e
from .categorical import _key
from .mcnemar import _token

_BATCH_COLUMNS = 60


def _compatible(left, right, positive):
    union = left | right
    return (left and right and len(union) == 2 and len({key[0] for key in union}) == 1
            and (not positive or any(token == positive for _, token in union)))


def _first_compatible_pair(states, positive):
    """Find the first ranked pair using indexes for singleton and full coding."""
    exact = {}
    doubles = {}
    singletons = {}
    result = None
    for right, keys in enumerate(states):
        if not keys:
            continue
        observed_positive = not positive or any(token == positive for _, token in keys)
        if len(keys) == 2:
            options = [exact.get(coding) for coding in (keys, *(frozenset([key]) for key in keys))]
            if observed_positive:
                for key in keys:
                    doubles.setdefault(key, right)
            else:
                options = []
        else:
            key, = keys
            options = [doubles.get(key)]
            first_states = singletons.setdefault(key[0], [])
            options.extend(index for state, index, is_positive in first_states
                           if state != key and (observed_positive or is_positive))
            if len(first_states) < 2 and all(state != key for state, _, _ in first_states):
                first_states.append((key, right, observed_positive))
            # With a declared positive state, a later singleton may be the first
            # occurrence of that state and must be indexed separately.
            if positive and observed_positive and all(state != key for state, _, _ in first_states):
                first_states.append((key, right, True))
        exact.setdefault(keys, right)
        left = min((index for index in options if index is not None), default=None)
        if left is not None:
            pair = (left, right)
            result = min(result, pair) if result is not None else pair
    return result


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
    choices=[item for item in result['candidates'] if item['eligible']]
    preferred=list(request.features) if len(request.features)==2 and len(set(request.features))==2 else []
    if len(choices)<2:
        result['selected']=[]
        result['warnings'].append('Choose two matched columns compatible with the selected typed positive state.')
        return result
    from .preflight import scan
    states=[]
    source=e.source(identifier)
    with e.session() as connection:
        for offset in range(0,len(choices),_BATCH_COLUMNS):
            batch=choices[offset:offset+_BATCH_COLUMNS]
            expressions=[]
            for index,candidate in enumerate(batch):
                name=candidate['column'];col=columns[name];value=e.ident(name)
                valid=f'{e.finite(name)} IS NOT NULL' if col['numeric'] else f'{value} IS NOT NULL'
                expressions.extend([f'min({value}) FILTER (WHERE {valid}) AS lo{index}',f'max({value}) FILTER (WHERE {valid}) AS hi{index}'])
                # Approximate cardinality requires a native exact count.
                expressions.append(f'count(DISTINCT {value}) FILTER (WHERE {valid}) AS n{index}' if candidate['unique_approximate'] else f'{int(col["unique"])} AS n{index}')
            bounds=scan(connection,f'SELECT {",".join(expressions)} FROM ({source}) AS category_candidates')[0]
            for index in range(len(batch)):
                values=(bounds[f'lo{index}'],bounds[f'hi{index}'])
                keys=frozenset()
                if 0<int(bounds[f'n{index}'])<=2:
                    try:
                        keys=frozenset((key[0],_token(key)) for value in values if (key:=_key(value)) is not None)
                    except HTTPException:
                        # An oversized state cannot be used to define the matched coding.
                        pass
                states.append(keys)
    selected=[]
    pair=None
    indices={item['column']:i for i,item in enumerate(choices)}
    if len(preferred)==2 and all(name in indices for name in preferred):
        first,second=(indices[name] for name in preferred)
        if _compatible(states[first],states[second],positive):
            pair=(first,second)
    if pair is None:
        pair=_first_compatible_pair(states,positive)
    if pair is not None:
        selected=[choices[index]['column'] for index in pair]
    result['selected']=selected
    result['categorical_screening']={'checked_columns':len(choices),'batch_columns':_BATCH_COLUMNS,
        'basis':'Full-source native category bounds per eligible candidate; selected columns share two typed states. Pairwise completeness and matching still require preflight.'}
    if not selected:result['warnings'].append('No compatible matched pair was found among the checked candidates. Check positive state/coding or choose columns manually.')
    result['basis']+=' McNemar selection preserves native numeric/boolean/text state identity and the selected positive token; it never remaps states. An existing compatible ordered pair is preserved; statistical metadata cannot infer before/after roles.'
    return result
