"""Pure Welch workflow policy; statistics and group availability stay in its module."""
from fastapi import HTTPException

MAX_GROUPS=20
SUMMARY_PRECISION=80
COORDINATE_TYPE='float64'


def validate_settings(request,features=None):
    if getattr(request,'welch_contrasts','none') not in {'none','all_pairs'}:
        raise HTTPException(422,'Welch contrasts must be none or all_pairs; requested-pair controls are not implemented.')
    if request.execution_mode not in {'auto','exact'}:
        raise HTTPException(422,'Welch ANOVA uses all filtered observations in auto/exact mode; prepare a cohort filter rather than requesting sample/latest execution.')
    if request.persist_model or request.tuning.enabled or request.scenario_run_id or request.scenario is not None:
        raise HTTPException(422,'Welch ANOVA does not support model storage, prediction scenarios or parameter search.')
    if features is not None and (len(features)!=1 or not request.group or request.group in features):
        raise HTTPException(422,'Each Welch ANOVA child requires one numeric measurement and a different scalar group column.')
