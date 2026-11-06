"""Persist a scenario through the normal durable analysis job and board contract."""
import copy
import hashlib
import json
from datetime import datetime, timezone
from fastapi import HTTPException
from .simulation import simulate


def saved_result(dataset_id, request):
    from ... import analysis_runs
    source=analysis_runs.get(request.scenario_run_id)['result']
    if source.get('dataset_id')!=dataset_id:raise HTTPException(422,'Scenario dataset must match the saved analysis.')
    response=simulate(source.get('simulation'),request.scenario)
    from .input_support import fields
    rows=[{'predictor':key,'baseline':response['baseline_values'][key],'scenario':value} for key,value in request.scenario.values.items()]
    outputs=[]
    for label,value in [('baseline',response['baseline']),('scenario',response['scenario'])]:
        outputs.append({'case':label,'prediction':value['prediction'],'probabilities':json.dumps(value.get('probabilities',{}),ensure_ascii=False),**fields(value['joint_support'])})
    curve=[{'input':row['input'],'prediction':row['prediction'],'extrapolated':row['extrapolated'],'probabilities':json.dumps(row.get('probabilities',{}),ensure_ascii=False),**fields(row['joint_support'])} for row in response['curve']]
    tables=[{'title':'Scenario inputs','columns':['predictor','baseline','scenario'],'rows':rows},{'title':'Scenario prediction','columns':['case','prediction','probabilities','support_status','support_reason','support_distance'],'rows':outputs}]
    if curve:tables.append({'title':'Prediction sensitivity','columns':['input','prediction','extrapolated','probabilities','support_status','support_reason','support_distance'],'rows':curve})
    plot=None
    if curve and isinstance(curve[0]['prediction'],(float,int)):
        plot={'kind':'scatter','x_label':request.scenario.vary,'y_label':source['simulation']['target'],'data':[{'x':r['input'],'y':r['prediction'],'size':1,'group':'Model sensitivity'} for r in curve]}
    if curve and response['scenario'].get('probabilities'):
        plot={'kind':'scatter','x_label':request.scenario.vary,'y_label':'Class probability','data':[{'x':r['input'],'y':probability,'size':1,'group':label} for r in response['curve'] for label,probability in r.get('probabilities',{}).items()]}
    if response.get('surface'):
        surface = response['surface']
        tables.append({'title':'Two-predictor response grid','columns':['x','y','value','extrapolated','support_status','support_reason','support_distance'],'rows':surface['cells']})
        plot = {'kind':'heatmap','source_rows':len(surface['cells']),'data':[], 'surface':surface}
    basis=copy.deepcopy(source.get('basis') or {})
    basis['computed_at']=datetime.now(timezone.utc).isoformat()
    basis['conditions_token']=hashlib.sha256(json.dumps(request.scenario.model_dump(),sort_keys=True).encode()).hexdigest()
    return {**source,'parameters':request.model_dump(),'tables':tables,'metrics':[],'plot':plot,'basis':basis,'scenario_result':response,'scenario_generated_at':datetime.now(timezone.utc).isoformat(),'notes':response['notes']+['Fixed scenario from a saved fitted predictor. Dataset refresh and dashboard filters do not refit this model. Outside training range: '+', '.join(response['outside_training_range'])]}
