"""Constraint columns retain every row and declared decision-variable semantics."""
from .additional.catalog import get_spec


def refine(request,rows,result):
    spec=get_spec(request.method)
    if not spec or spec['family']!='optimization':return result
    for item in result['candidates']:
        if not item['eligible']:continue
        reasons=[]
        if item['joint_count']!=rows:reasons.append('complete_constraint_rows_required')
        if rows>spec['max_rows']:reasons.append('constraint_row_limit')
        if item['min'] is not None and item['min'] < -1e12 or item['max'] is not None and item['max'] > 1e12:reasons.append('constraint_scale_required')
        if reasons:item['eligible']=False;item['reasons'][:0]=reasons
    result['candidates'].sort(key=lambda item:(not item['eligible'],-item['score'],item['column']))
    eligible={item['column'] for item in result['candidates'] if item['eligible']}
    declared=list(dict.fromkeys([*request.objective,*request.integer_features]))
    if declared:
        result['selected']=declared if len(declared)<=spec['maximum_features'] and set(declared)<=eligible else []
        if not result['selected']:result['warnings'].append('Declared decision columns are incomplete, outside the supported scale, or unavailable. No constraint rows or declared variables were silently removed.')
    else:
        result['selected']=[item['column'] for item in result['candidates'] if item['eligible']][:spec['maximum_features']]
    if not any(value!=0 for value in request.objective.values()):
        result['warnings'].append('Choose objective coefficients after selecting decision columns. Metadata cannot infer an optimization objective; MILP also requires integer-variable choices.')
    result['basis']+=' Optimization requires complete full-source constraint rows. Declared objective/integer variables are preserved; unrelated numeric columns are not added to an existing objective.'
    return result
