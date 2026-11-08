"""Data-only selected-cohort HDBSCAN eligibility, with no tree or strengths fit."""
from fastapi import HTTPException
from ... import engine as e
from .density_hierarchy_policy import validate,budget


def check(connection,source,request,profile):
    try:
        features=list(dict.fromkeys(request.features));validate(request,features)
        columns={c['name']:c for c in profile['columns']}
        if any(name not in columns or not columns[name]['numeric'] for name in features):
            raise HTTPException(422,'Select existing numeric measurements for HDBSCAN.')
        from .adaptive import prepare_sql,messages
        selected,selection=prepare_sql(connection,source,request.model_copy(update={'features':features}),profile)
        projection=','.join(f'{e.finite(name)} AS {e.ident(name)}' for name in features)
        frame=connection.execute(f'SELECT {projection} FROM ({selected}) AS bounded_cohort LIMIT {selection.selected+1}').fetchdf()
        if len(frame)>budget(request,features)['row_budget']:raise HTTPException(422,'Selected HDBSCAN rows exceed the quadratic fitting budget.')
        from .density_hierarchy import validate_cohort
        cohort=validate_cohort(frame,request,features)
        summary=dict(cohort.summary,source_rows=selection.population,eligible_rows=selection.eligible,excluded_invalid_rows=selection.population-selection.eligible)
        warnings=messages(selection,request)
        warnings.append('Sklearn minimum samples includes the observation itself; auto0 resolves to minimum cluster size. Noise is a valid density outcome, not excluded invalid data.')
        if summary['constant_features']:warnings.append('Constant coordinates provide no observed separation; all-noise/one-cluster outcomes do not establish natural classes.')
        return {'valid':True,'errors':[],'warnings':warnings,'valid_rows':len(frame),'automatic_selection':selection.receipt(),
                'resource_budget':budget(request,features),'cohort_validation':summary}
    except HTTPException as exc:
        return {'valid':False,'errors':[str(exc.detail)],'warnings':[],'valid_rows':None,'resource_budget':budget(request)}
