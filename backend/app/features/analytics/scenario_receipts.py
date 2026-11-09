"""Explicit stored hypothetical outputs, never historical prediction rows/state."""
import math

from fastapi import HTTPException
from pydantic import ValidationError

from .evaluation import public_evaluation
from .simulation import ScenarioRequest

INTERPRETATION='Hypothetical predictions from the recorded fitted model; not observed outcomes, causal effects, scenario-specific accuracy or prediction confidence.'
TABLES=frozenset({'Scenario inputs','Scenario prediction','Prediction sensitivity','Two-predictor response grid'})


def is_scenario(source):
    parameters=source.get('parameters') or {}
    return (isinstance(parameters,dict) and isinstance(parameters.get('scenario_run_id'),str)
        and bool(parameters['scenario_run_id']) and isinstance(source.get('scenario_generated_at'),str)
        and bool(source['scenario_generated_at']) and isinstance(source.get('scenario_result'),dict))


def finite(value):
    return type(value) in (int,float) and math.isfinite(value)


def checked(source):
    if not is_scenario(source):raise HTTPException(422,'A recorded saved scenario artifact is required.')
    try:request=ScenarioRequest.model_validate(source['parameters'].get('scenario'))
    except ValidationError as exc:raise HTTPException(422,'Stored scenario settings are invalid.') from exc
    state=source.get('simulation') or {}
    if not isinstance(state,dict):raise HTTPException(422,'Stored scenario model metadata is invalid.')
    features=state.get('features')
    if (not isinstance(features,list) or not 1<=len(features)<=30 or not all(isinstance(name,str) for name in features)
        or len(set(features))!=len(features) or set(request.values)!=set(features)):
        raise HTTPException(422,'Stored scenario predictors must match the recorded fitted model.')
    classes=state.get('classes',[]) if state.get('classification') else []
    if not isinstance(classes,list) or len(classes)>20 or not all(isinstance(label,str) for label in classes) or len(set(classes))!=len(classes):
        raise HTTPException(422,'Stored scenario class dictionary is invalid.')
    response=source['scenario_result']
    for key in ('baseline','scenario'):
        case=response.get(key)
        if not isinstance(case,dict):raise HTTPException(422,'Stored scenario predictions are unavailable.')
        if classes:
            probabilities=case.get('probabilities')
            if (case.get('prediction') not in classes or not isinstance(probabilities,dict)
                or set(probabilities)!=set(classes) or not all(finite(value) and 0<=value<=1 for value in probabilities.values())):
                raise HTTPException(422,'Stored scenario class probabilities are invalid.')
        elif not finite(case.get('prediction')):raise HTTPException(422,'Stored scenario prediction is nonfinite.')
    return request,response,classes


def case_receipt(case,classes):
    result=({'predicted_class_index':classes.index(case['prediction']),
        'probabilities':[{'class_index':i,'probability':case['probabilities'][label]} for i,label in enumerate(classes)]}
        if classes else {'prediction':case['prediction']})
    support=case.get('joint_support') or {}
    if not isinstance(support,dict):raise HTTPException(422,'Stored scenario support metadata is invalid.')
    result['joint_support']={key:value for key,value in support.items() if key in {'status','reason','distance'}
        and (value is None or isinstance(value,(str,bool)) or finite(value))}
    return result


def agent_summary(source,*,offset=0,limit=20):
    request,response,classes=checked(source)
    outside=response.get('outside_training_range',[])
    if not isinstance(outside,list) or len(outside)>30 or not all(name in request.values for name in outside):
        raise HTTPException(422,'Stored scenario extrapolation receipt is invalid.')
    result={'method':source.get('method'),'metrics':[],'tables':[],
        'scenario_output':{'kind':'stored_hypothetical','source_run_id':source['parameters']['scenario_run_id'],
            'generated_at':source['scenario_generated_at'],'output_cases':2,'class_count':len(classes),
            'baseline':case_receipt(response['baseline'],classes),'scenario':case_receipt(response['scenario'],classes),
            'outside_training_range':list(outside),'interpretation':INTERPRETATION,
            'evaluation_basis':'The evaluation belongs to the original fitted model, not a new validation of these hypothetical inputs.'},
        'evaluation':public_evaluation(source.get('evaluation')),'notes':[INTERPRETATION],
        'available_views':{'summary':True,'plot':bool(source.get('plot')),
            'tables':[{'table_index':i,'title':table['title']} for i,table in enumerate(source.get('tables',[])) if table.get('title') in TABLES]},
        'scope':'Only two stored hypothetical outputs; no raw historical predictions, sensitivity/grid rows, coefficients or model state.'}
    if classes:
        from .approved_evidence import indexed_class_label_page
        result=indexed_class_label_page(result,classes,offset=offset,limit=limit)
    return result


def public_plot(source):
    request,response,classes=checked(source)
    plot=source.get('plot')
    if not isinstance(plot,dict):return None
    if plot.get('kind')=='scatter':
        data=plot.get('data')
        if (not request.vary or not isinstance(data,list) or len(data)>51*max(1,len(classes))
            or not isinstance(plot.get('x_label'),str) or not isinstance(plot.get('y_label'),str)):
            raise HTTPException(422,'Stored sensitivity curve exceeds its bounded scenario shape.')
        if not all(isinstance(row,dict) and finite(row.get('x')) and finite(row.get('y')) and finite(row.get('size',1))
            and (row.get('group') in classes if classes else row.get('group')=='Model sensitivity') for row in data):
            raise HTTPException(422,'Stored sensitivity points are invalid.')
        return {'kind':'scatter','x_label':plot.get('x_label'),'y_label':plot.get('y_label'),
            'data':[{key:value for key,value in row.items() if key in {'x','y','size','group'}
                and (isinstance(value,str) or finite(value))} for row in data]}
    surface=plot.get('surface')
    if plot.get('kind')!='heatmap' or request.surface is None or not isinstance(surface,dict):
        raise HTTPException(422,'Stored scenario plot is not a bounded sensitivity curve or response surface.')
    xs,ys,cells=surface.get('xs'),surface.get('ys'),surface.get('cells')
    points=request.surface.points
    if (not isinstance(xs,list) or not isinstance(ys,list) or len(xs)!=points or len(ys)!=points
        or not all(finite(value) for value in xs+ys) or not isinstance(cells,list) or len(cells)!=points*points or len(cells)>441):
        raise HTTPException(422,'Stored response surface exceeds its bounded grid.')
    if not all(isinstance(cell,dict) and all(finite(cell.get(key)) for key in ('x','y','value')) for cell in cells):
        raise HTTPException(422,'Stored response surface cells are invalid.')
    if {(cell['x'],cell['y']) for cell in cells}!={(x,y) for x in xs for y in ys}:
        raise HTTPException(422,'Stored response surface cells do not match the declared grid.')
    scalar_fields={'x_label','y_label','value_label','class_label','display','rotation','elevation','minimum','maximum','joint_support_note'}
    selected={key:value for key,value in surface.items() if key in scalar_fields
        and (value is None or isinstance(value,(str,bool)) or finite(value))}
    selected.update(xs=list(xs),ys=list(ys),cells=[{key:value for key,value in cell.items() if key in {
        'x','y','value','extrapolated','support_status','support_reason','support_distance'}
        and (value is None or isinstance(value,(str,bool)) or finite(value))} for cell in cells])
    counts=surface.get('joint_support_counts')
    if isinstance(counts,dict):selected['joint_support_counts']={key:value for key,value in counts.items()
        if key in {'outside','within_summary','unknown'} and type(value) is int and value>=0}
    return {'kind':'heatmap','source_rows':len(cells),'data':[],'surface':selected}
