"""Bounded native projections; forecasts and constraint systems never sample rows."""
import pandas as pd
from .... import engine as e
from ..adaptive import prepare_sql
from .catalog import METHODS,FORECASTS,TARGETED,CLASSIFIERS
from .contracts import validate_roles,parameters,roles,fail


def load_sql(connection,source,request,profile):
    spec=METHODS[request.method];p=parameters(request)
    columns={column['name']:column for column in profile['columns']}
    validate_roles(request,columns)
    if request.method in FORECASTS:
        from ..regular_series import load_sql as regular_sql
        scope='full' if request.execution_mode=='exact' else 'latest' if request.execution_mode=='latest' else 'auto'
        series=regular_sql(connection,source,profile,order=request.order_column,measure=request.features[0],scope=scope,
            window_rows=min(p['window_rows'],spec['max_rows']),max_rows=spec['max_rows'],
            grid=request.hyperparameters.series_grid,time_zone=request.hyperparameters.series_time_zone)
        return pd.DataFrame({request.features[0]:series.values,request.order_column:series.native_order}),None,series
    names=roles(request)
    if spec['family']=='optimization':
        total=connection.execute(f'SELECT count(*) FROM ({source})').fetchone()[0]
        if total>spec['max_rows']:fail(f'Optimization retains every constraint; prepare at most {spec["max_rows"]} constraint rows. No constraints are sampled or dropped.')
        projection=','.join(e.ident(name) for name in names)
        rows=connection.execute(f'SELECT {projection} FROM ({source}) LIMIT {spec["max_rows"]+1}').fetchall()
        frame=pd.DataFrame.from_records(rows,columns=names)
        if frame.isna().any().any():fail('Constraint coefficients, RHS and declared relations must be complete; no constraint rows are dropped.')
        from ..adaptive import Selection
        return frame,Selection('full',int(total),int(total),len(frame),spec['max_rows']),None
    seed=p.get('seed',42)
    selected_request=request.model_copy(update={'hyperparameters':request.hyperparameters.model_copy(update={'seed':seed})})
    selected,selection=prepare_sql(connection,source,selected_request,profile)
    # Preserve native DECIMAL/HUGEINT count identity until count-domain checks.
    # A DOUBLE projection could round a fractional count into an integer.
    projection=','.join(f'{e.finite(name)} AS {e.ident(name)}' if name in request.features or name==request.target and request.method in TARGETED and request.method not in CLASSIFIERS and request.method!='poisson_regression' else e.ident(name) for name in names)
    rows=connection.execute(f'SELECT {projection} FROM ({selected}) AS fitting_rows LIMIT {selection.selected+1}').fetchall()
    if len(rows)>spec['max_rows']:fail('Selected observations exceeded the fitting budget.')
    # fetchall keeps native class/group Decimal/int/bool labels, unlike Float64 coercion.
    frame=pd.DataFrame.from_records(rows,columns=names)
    if spec['family']=='mixed':
        condition=' AND '.join(f'{e.finite(name)} IS NOT NULL' for name in [*request.features,request.target])+f' AND {e.ident(request.group)} IS NOT NULL'
        groups=connection.execute(f'SELECT count(DISTINCT {e.ident(request.group)}) FROM ({source}) WHERE {condition}').fetchone()[0]
        if groups!=frame[request.group].nunique():fail('The fitting cohort did not retain every complete group. Prepare a smaller defined cohort retaining all groups; group omissions are never silent.')
    return frame,selection,None


def profile_frame(frame,connection):
    connection.register('additional_analysis_input',frame)
    schema=e.schema(connection,'SELECT * FROM additional_analysis_input')
    return {'rows':len(frame),'columns':[{'name':name,'dtype':dtype,'numeric':e.numeric(dtype)} for name,dtype in schema.items()]}
