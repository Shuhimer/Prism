"""Finite bounded cohort checks, with no replacement draws or interval computation."""
from fastapi import HTTPException
from ... import engine as e
from .bootstrap_policy import validate,budget


def check(connection,source,request,profile):
    try:
        features=list(dict.fromkeys(request.features));validate(request,features)
        columns={c['name']:c for c in profile['columns']}
        if len(features)!=1 or any(name not in columns or not columns[name]['numeric'] for name in features):
            raise HTTPException(422,'Each bootstrap mean interval requires one existing numeric measurement.')
        from .adaptive import prepare_sql,messages
        selected,selection=prepare_sql(connection,source,request.model_copy(update={'features':features}),profile)
        frame=connection.execute(f'SELECT {e.finite(features[0])} AS {e.ident(features[0])} FROM ({selected}) AS bounded_cohort LIMIT {selection.selected+1}').fetchdf()
        if len(frame)>budget(request,features)['row_budget']:raise HTTPException(422,'Selected bootstrap cohort exceeds the requested-family budget.')
        from .bootstrap_mean import validate_cohort
        summary=validate_cohort(frame,request,features)
        summary.update(source_rows=selection.population,eligible_rows=selection.eligible,excluded_invalid_rows=selection.population-selection.eligible)
        warnings=messages(selection,request)
        if summary['constant']:warnings.append('Constant empirical data gives a degenerate interval, not proof of zero population uncertainty.')
        if summary['assumption_status']=='unverified_assumptions':warnings.append('Independent representative observations are an unverified assumption; time/grouped designs need a different resampling method.')
        if len(frame)<10:warnings.append('Very small empirical cohorts can have poor bootstrap coverage.')
        tail=request.hyperparameters.bootstrap_resamples*(1-request.confidence_level)/2
        if tail<10:warnings.append('Few replacement replicates support each interval tail; increase resamples or lower the requested confidence level.')
        return {'valid':True,'errors':[],'warnings':warnings,'valid_rows':len(frame),'automatic_selection':selection.receipt(),
                'resource_budget':budget(request,features),'cohort_validation':summary,'tail_replicates':tail,'low_tail_resolution':tail<10}
    except HTTPException as exc:
        return {'valid':False,'errors':[str(exc.detail)],'warnings':[],'valid_rows':None,'resource_budget':budget(request)}
