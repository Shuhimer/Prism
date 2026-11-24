"""Analysis ECDF/normal-QQ reuse builder full-count/rank kernels, not source sampling."""
from contextvars import ContextVar
from fastapi import HTTPException
from ... import engine as e
from .adaptive import Selection,prepare_sql


# Chart builder requests use their own display limit. Independent analysis children
# share one result payload, including the QQ diagnostics attached to normality tests.
QQ_DISPLAY_POINTS = 5000
qq_display_points = ContextVar('analysis_qq_display_points', default=QQ_DISPLAY_POINTS)


def validate_workflow(request):
    if request.execution_mode not in {'auto','exact','sample'}:
        raise HTTPException(422,'Descriptive distributions support full auto/exact or an explicit uniform sample; latest is not an unordered cohort.')
    if request.persist_model or request.tuning.enabled or request.scenario_run_id or request.scenario is not None:
        raise HTTPException(422,'Descriptive distributions do not store predictive models, run scenarios or parameter searches.')


def validate_settings(request,columns):
    validate_workflow(request)
    if request.method not in {'ecdf','qq'} or len(request.features)!=1:
        raise HTTPException(422,'Each descriptive distribution child requires exactly one original numeric feature.')
    feature=request.features[0]
    if feature not in columns or not e.numeric(columns[feature]):
        raise HTTPException(422,'Choose an original numeric distribution measurement.')
    return feature


def _counts(connection,source,feature):
    return connection.execute(f'SELECT count(*),count({e.finite(feature)}) FROM ({source})').fetchone()


def run_sql(connection,source_sql,request,profile):
    from ...charts import ChartConfig
    from ..visualization.source import Source
    from ..visualization import ecdf,normal_qq
    columns=e.schema(connection,source_sql)
    feature=validate_settings(request,columns)
    population,eligible=_counts(connection,source_sql,feature)
    if not eligible:raise HTTPException(422,'Descriptive distributions require at least one finite observation; empty/invalid columns are not silently plotted.')
    selected_sql=source_sql
    selection=Selection('full',population,eligible,eligible,None)
    if request.execution_mode=='sample':
        selected_sql,selection=prepare_sql(connection,source_sql,request,{**profile,'rows':population,'columns':[{'name':name,'dtype':dtype,'numeric':e.numeric(dtype)} for name,dtype in columns.items()]})
    config=ChartConfig(kind=request.method,y=feature,max_points=qq_display_points.get() if request.method=='qq' else 5000,bins=60)
    source=Source(connection,selected_sql,columns,config)
    base={'kind':request.method,'source_rows':selection.selected,'note':''}
    rendered=ecdf.run(source,base) if request.method=='ecdf' else normal_qq.run(source,base,include_selections=False)
    meta=rendered['distribution'] if request.method=='ecdf' else rendered['qq']
    valid=meta['valid_rows']
    displayed=len(rendered['data'])
    if request.method=='ecdf':
        display_mode=meta['mode'];approximate=meta['approximate'];constant=len({row['x'] for row in rendered['data']})==1
        convention=meta['boundary_rule']
    else:
        display_mode='rank_thinned' if meta['thinned'] else 'all_ranks';approximate=False
        constant=meta['groups'][0]['status'] in {'constant','singleton'}
        convention=meta['plotting_positions']+'; '+meta['reference_line']
        rendered['qq']['point_selection']='none; completed analysis artifact, not a live source selection'
    receipt={'feature':feature,'source_rows':population,'eligible_rows':eligible,'selected_rows':valid,
        'excluded_invalid_rows':population-eligible,'unselected_eligible_rows':eligible-valid,
        'displayed_points':displayed,'display_mode':display_mode,'approximate':approximate,'constant_or_singleton':constant,
        'cohort_scope':'full_filtered_source' if valid==eligible else 'explicit_uniform_sample',
        'coordinate_type':meta['coordinate_type'],'projection_warning':meta.get('projection_warning'),
        'convention':convention,'source_sampling':valid<eligible,'selection_scope':'none'}
    plot={key:value for key,value in rendered.items() if key not in {'selections','note','source_rows'}}
    plot.update(kind=request.method,extended=True,selections=[])
    return {'method':request.method,'parameters':request.model_dump(),'source_rows':population,'used_rows':valid,
        'dropped_rows':population-valid,'sampled':valid<eligible,'sample_rows':valid if valid<eligible else None,
        'automatic_selection':selection.receipt(),'distribution_diagnostic':receipt,'metrics':[],
        'tables':[{'title':'Descriptive distribution scope','columns':list(receipt),'rows':[receipt]}],
        'plot':plot,'notes':['Descriptive distribution only; constant/singleton observations are valid and do not establish a distributional model.',
            'The declared full or explicitly selected cohort supplies all counts/ranks before bounded display. Display binning/thinning does not resample observations.',
            convention,'Completed analysis coordinates create no source filters. '+(meta.get('projection_warning') or '')]}


def run_frame(frame,request):
    with e.session() as connection:
        connection.register('analysis_distribution_input',frame)
        columns=e.schema(connection,'SELECT * FROM analysis_distribution_input')
        profile={'rows':len(frame),'columns':[{'name':name,'dtype':dtype,'numeric':e.numeric(dtype)} for name,dtype in columns.items()]}
        return run_sql(connection,'SELECT * FROM analysis_distribution_input',request,profile)


def preflight(connection,source_sql,request,profile):
    try:
        columns=e.schema(connection,source_sql);feature=validate_settings(request,columns)
        total,n=_counts(connection,source_sql,feature)
        if not n:raise HTTPException(422,'At least one finite observation is required for this descriptive distribution.')
        selection=Selection('full',total,n,n,None)
        if request.execution_mode=='sample':
            _,selection=prepare_sql(connection,source_sql,request,{**profile,'rows':total,'columns':[{'name':name,'dtype':dtype,'numeric':e.numeric(dtype)} for name,dtype in columns.items()]})
        selected=selection.selected
        return {'valid':True,'errors':[],'warnings':[],'valid_rows':n,'source_rows':total,'automatic_selection':selection.receipt(),
            'distribution_scope':{'feature':feature,'eligible_rows':n,'selected_rows':selected,'minimum_rows':1,
                'constant_allowed':True,'cohort_scope':'explicit_uniform_sample' if selected<n else 'full_filtered_source',
                'display_policy':'Full counts/ranks first; ECDF exact ≤5000 distinct points else60common bins; QQ full native Hazen/type7 ranks with ≤5000 display points.'}}
    except HTTPException as exc:return {'valid':False,'errors':[str(exc.detail)],'warnings':[],'valid_rows':None}
