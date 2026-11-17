"""Bounded method discovery; detailed controls are fetched only for chosen methods."""
import json
from fastapi import HTTPException
from .catalog import catalog
from .additional.catalog import METHODS
from .agent_inputs import selection_contract


def discover(methods=()):
    value=catalog();known={method for category in value['categories'] for method in category['methods']}
    selected=list(dict.fromkeys(methods))
    if len(selected)>8 or set(selected)-known:raise HTTPException(422,'Choose at most eight known analysis method IDs for parameter details.')
    result={'categories':value['categories'],'methodology':value['methodology'],'navigation':value['navigation'],'method_count':len(known),
            'methods':{method:{'label':spec['label'],'description':spec['description']} for method,spec in METHODS.items()},
            'guidance':{'tool':'analysis_guidance','analysis_category':'guide','start':{'answers':{}},'purpose':'Choose a question and study design before a method; guidance does not validate data or execute an analysis.'},
            'usage':'When the appropriate method is unclear, use analysis_guidance first. Choose method IDs from categories, then call analysis_catalog with methods:[...] (at most 8) for required roles, parameter defaults/ranges and execution limits before run_analysis. AutoML and deep learning are not included.',
            'limits':value['limits'],'workflow':value['workflow']}
    if selected:
        controls=value['parameter_controls']
        result['details']={method:{'input_roles':value['input_roles'].get(method), 'selection_contract':selection_contract(method),
            'sample_requirement':value['sample_requirements'][method],
            'feature_policy':value['feature_policies'][method],'automatic_strategy':value['automatic_strategies'][method],
            'execution_scope':value['execution_scopes'][method],'parameter_controls':controls['methods'][method],
            'hyperparameter_schema':{key:controls['schema'][key] for key in controls['methods'][method]['hyperparameters'] if key in controls['schema']}}
            for method in selected}
    if len(json.dumps(result,ensure_ascii=False).encode())>=64000:
        raise HTTPException(422,'Requested method details exceed the response budget; request fewer methods.')
    return result
