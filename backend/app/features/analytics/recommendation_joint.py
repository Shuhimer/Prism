"""Bounded joint checks for methods that require independent numeric directions."""
import numpy as np
from ... import engine as e
from .stable_coordinates import fit_portable
from .feature_candidates import required_roles

METHODS=frozenset({'hotelling','mixed_effects','fast_ica','poisson_regression'})
ROW_LIMIT = 2000
BATCH_COLUMNS = 60
SAMPLE_CELLS = 2_000_000
SEED = 42


def refine(identifier,request,profile,result):
    if request.method not in METHODS or not result['selected']:return result
    limit=result['maximum_features'];minimum=result['minimum_features']
    names=[item['column'] for item in result['candidates'] if item['eligible']]
    if not names:return result
    columns={item['name']:item for item in profile['columns']}
    roles=[name for name in required_roles(request) if name in columns]
    conditions=[f'{e.finite(name) if columns[name]["numeric"] else e.ident(name)} IS NOT NULL' for name in roles]
    values=[e.finite(name) for name in names]
    any_valid=f'coalesce({",".join(values)})' if len(values)>1 else values[0]
    where=' AND '.join([f'{any_valid} IS NOT NULL',*conditions])
    aliases=[f'candidate_{index}' for index in range(len(names))]
    projection=','.join(f'{value} AS {alias}' for value,alias in zip(values,aliases))
    count_target=request.method=='poisson_regression' and request.target in columns and columns[request.target]['numeric']
    if count_target:projection+=f',{e.finite(request.target)} AS count_target'
    row_limit=min(ROW_LIMIT,max(1,SAMPLE_CELLS//(len(names)+int(count_target))))
    source=e.source(identifier)
    chosen=[];skipped=[]
    with e.session() as connection:
        connection.execute('SET threads=1')
        connection.execute(
            f'CREATE TEMP TABLE recommendation_sample AS SELECT {projection} '
            f'FROM (SELECT * FROM ({source}) AS candidates WHERE {where}) AS eligible '
            f'USING SAMPLE reservoir({row_limit} ROWS) REPEATABLE({SEED})')
        sampled_rows=connection.execute('SELECT count(*) FROM recommendation_sample').fetchone()[0]
        if count_target:
            from .additional.count_regression import separated
        for offset in range(0,len(names),BATCH_COLUMNS):
            if len(chosen)>=limit:break
            batch=range(offset,min(offset+BATCH_COLUMNS,len(names)))
            indices=[*chosen,*batch]
            projected=[aliases[i] for i in indices]+(['count_target'] if count_target else [])
            rows=connection.execute(f'SELECT {",".join(projected)} FROM recommendation_sample').fetchall()
            matrix=np.asarray(rows,dtype=float).reshape(-1,len(projected))
            accepted=list(range(len(chosen)))
            for position,index in enumerate(batch,start=len(chosen)):
                if len(chosen)>=limit:break
                trial=[*accepted,position]
                values=matrix[:,trial]
                complete=np.isfinite(values).all(axis=1)
                values=values[complete]
                if len(values)>len(trial)+1:
                    scaled,_=fit_portable(values)
                    if np.linalg.matrix_rank(scaled)==len(trial) and (
                            not count_target or not separated(np.c_[np.ones(len(values)),scaled],matrix[complete,-1])):
                        accepted.append(position)
                        chosen.append(index)
                        continue
                skipped.append(names[index])
    selected=[names[index] for index in chosen]
    result['selected']=selected if len(selected)>=minimum else []
    result['joint_screening']={'rows':sampled_rows,'row_limit':row_limit,'candidate_columns':len(chosen)+len(skipped),
        'selected_columns':len(result['selected']),'skipped_columns':skipped,'seed':SEED,
        'basis':'Greedy centered/scaled rank and complete-row checks on a bounded role-valid sample; not predictive importance or proof about every source row.'}
    if skipped:result['warnings'].append('Some high-ranked columns were not selected because the joint screening sample was redundant or lacked enough shared observations.')
    if count_target:
        result['warnings'].append('The bounded count-model screen also skips predictors that separate zero counts; final training-cohort preflight remains required.')
        result['joint_screening']['basis']+=' Poisson candidates also undergo a zero-count separation feasibility check.'
        result['basis']+=' Count targets are used only to screen zero-count separation, not to rank predictive association.'
    if len(selected)<minimum:result['warnings'].append('The bounded joint sample cannot support the requested independent directions. Review features/components or prepare a representative cohort.')
    result['basis']+=' Joint rank screening for this method uses at most 2,000 role-valid rows and examines ranked candidates until selection is full or all candidates are checked; final preflight remains required.'
    return result
