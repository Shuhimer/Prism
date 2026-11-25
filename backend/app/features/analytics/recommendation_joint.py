"""Bounded joint checks for methods that require independent numeric directions."""
import numpy as np
from ... import engine as e
from .stable_coordinates import fit_portable
from .feature_candidates import required_roles

METHODS=frozenset({'hotelling','mixed_effects','fast_ica','poisson_regression'})


def refine(identifier,request,profile,result):
    if request.method not in METHODS or not result['selected']:return result
    limit=result['maximum_features'];minimum=result['minimum_features']
    candidates=[item for item in result['candidates'] if item['eligible']][:min(60,max(2*limit,minimum))]
    names=[item['column'] for item in candidates]
    if not names:return result
    columns={item['name']:item for item in profile['columns']}
    roles=[name for name in required_roles(request) if name in columns]
    conditions=[f'{e.finite(name) if columns[name]["numeric"] else e.ident(name)} IS NOT NULL' for name in roles]
    any_valid=' OR '.join(f'{e.finite(name)} IS NOT NULL' for name in names)
    where=' AND '.join([f'({any_valid})',*conditions])
    projection=','.join(f'{e.finite(name)} AS {e.ident(name)}' for name in names)
    count_target=request.method=='poisson_regression' and request.target in columns and columns[request.target]['numeric']
    if count_target:projection+=f',{e.finite(request.target)} AS count_target'
    source=e.source(identifier)
    with e.session() as connection:
        connection.execute('SET threads=1')
        rows=connection.execute(f'SELECT {projection} FROM (SELECT * FROM ({source}) AS candidates WHERE {where}) AS eligible USING SAMPLE reservoir(2000 ROWS) REPEATABLE(42)').fetchall()
    matrix=np.asarray(rows,dtype=float).reshape(-1,len(names)+int(count_target))
    chosen=[];skipped=[]
    for i,name in enumerate(names):
        if len(chosen)>=limit:break
        indices=[*chosen,i];values=matrix[:,indices]
        complete=np.isfinite(values).all(axis=1)
        values=values[complete]
        if len(values)<=len(indices)+1:
            skipped.append(name);continue
        scaled,_=fit_portable(values)
        if np.linalg.matrix_rank(scaled)<len(indices):
            skipped.append(name);continue
        if count_target:
            from .additional.count_regression import separated
            if separated(np.c_[np.ones(len(values)),scaled],matrix[complete,-1]):
                skipped.append(name);continue
        chosen=indices
    selected=[names[index] for index in chosen]
    result['selected']=selected if len(selected)>=minimum else []
    result['joint_screening']={'rows':len(matrix),'row_limit':2000,'candidate_columns':len(names),
        'selected_columns':len(result['selected']),'skipped_columns':skipped,'seed':42,
        'basis':'Greedy centered/scaled rank and complete-row checks on a bounded role-valid sample; not predictive importance or proof about every source row.'}
    if skipped:result['warnings'].append('Some high-ranked columns were not selected because the joint screening sample was redundant or lacked enough shared observations.')
    if count_target:
        result['warnings'].append('The bounded count-model screen also skips predictors that separate zero counts; final training-cohort preflight remains required.')
        result['joint_screening']['basis']+=' Poisson candidates also undergo a zero-count separation feasibility check.'
        result['basis']+=' Count targets are used only to screen zero-count separation, not to rank predictive association.'
    if len(selected)<minimum:result['warnings'].append('The bounded joint sample cannot support the requested independent directions. Review features/components or prepare a representative cohort.')
    result['basis']+=' Joint rank screening for this method uses at most 2,000 role-valid rows and 60 candidate columns; final preflight remains required.'
    return result
