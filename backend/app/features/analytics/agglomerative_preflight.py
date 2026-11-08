"""Bounded complete-cohort validation; never fits a linkage/tree."""
from fastapi import HTTPException
from ... import engine as e
from .agglomerative_policy import validate,budget


def check(connection,source,request,profile):
    try:
        features=list(dict.fromkeys(request.features))
        validate(request,features)
        columns={c['name']:c for c in profile['columns']}
        if any(name not in columns or not columns[name]['numeric'] for name in features):
            raise HTTPException(422,'Select existing numeric measurements for agglomerative clustering.')
        from .adaptive import prepare_sql,messages
        selected,selection=prepare_sql(connection,source,request.model_copy(update={'features':features}),profile)
        projection=','.join(f'{e.finite(name)} AS {e.ident(name)}' for name in features)
        frame=connection.execute(f'SELECT {projection} FROM ({selected}) AS bounded_cohort LIMIT {selection.selected+1}').fetchdf()
        if len(frame)>budget(request,features)['row_budget']:
            raise HTTPException(422,'Agglomerative selected rows exceed the quadratic fitting budget.')
        from .agglomerative import validate_cohort
        cohort=validate_cohort(frame,request,features)
        warnings=messages(selection,request)
        if cohort.summary.get('constant_features'):warnings.append('Constant features provide no separation; tied zero-height splits and a one-cluster baseline do not establish natural groups.')
        return {'valid':True,'errors':[],'warnings':warnings,
                'valid_rows':len(frame),'automatic_selection':selection.receipt(),
                'resource_budget':budget(request,features),'cohort_validation':cohort.summary}
    except HTTPException as exc:
        return {'valid':False,'errors':[str(exc.detail)],'warnings':[],'valid_rows':None,'resource_budget':budget(request)}
