"""Independent numeric checks for same-evaluation binary diagnostics."""
import copy
import json

import numpy as np
import pytest
from sklearn.metrics import average_precision_score, roc_auc_score
from fastapi import HTTPException

from app.features.analytics.classifier_diagnostics import build
from app.features.analytics.diagnostic_contract import diagnostic_projection, select_diagnostic


def test_tied_probabilities_fixed_bins_endpoints_and_hand_reference():
    scores = np.array([0., .5, .5, 1.])
    proba = np.column_stack([1-scores,scores])
    before = proba.copy()
    result = build(np.array(['N','N','Y','Y']),proba,['N','Y'],{'evaluation_kind':'holdout','test_rows':4})
    assert np.array_equal(before,proba)
    assert result['reliability']['metrics'][0]['value'] == .125
    assert result['precision_recall']['metrics'][0]['value'] == pytest.approx(5/6)
    assert result['roc']['metrics'][0]['value'] == .875
    bins = result['reliability']['tables'][0]['rows']
    assert len(bins) == 10 and sum(row['count'] for row in bins) == 4
    assert bins[0]['count'] == bins[9]['count'] == 1
    assert bins[5]['count'] == 2 and bins[5]['mean_probability'] == bins[5]['observed_fraction'] == .5
    assert bins[1]['count'] == 0 and bins[1]['observed_fraction'] is None
    assert bins[9]['upper_inclusive'] and not bins[0]['upper_inclusive']
    assert all(component['receipt']['positive_class']=='Y' and component['receipt']['prevalence']==.5 for component in result.values())
    assert all('threshold' not in row for component in result.values() for row in component['tables'][0]['rows'])


def test_metric_before_thinning_and_class_order_reversal():
    rng = np.random.default_rng(33)
    y = rng.integers(0,2,1000)
    scores = rng.uniform(size=1000)
    result = build(y,np.column_stack([1-scores,scores]),[0,1],max_points=7)
    assert result['precision_recall']['metrics'][0]['value'] == average_precision_score(y,scores)
    assert result['roc']['metrics'][0]['value'] == roc_auc_score(y,scores)
    assert result['roc']['receipt']['display_thinned'] and result['roc']['receipt']['displayed_points']==7
    assert result['roc']['plot']['data'][0]['x']==0 and result['roc']['plot']['data'][-1]['x']==1
    reversed_ = build(y,np.column_stack([scores,1-scores]),[1,0])
    assert reversed_['roc']['receipt']['positive_class']=='0'
    assert reversed_['roc']['metrics'][0]['value']==pytest.approx(result['roc']['metrics'][0]['value'])


@pytest.mark.parametrize('y,p,classes', [([0,1,2],np.eye(3),[0,1,2]),
    ([0,0],[[.2,.8],[.3,.7]],[0,1]),([0,1],[[0,1],[np.nan,0]],[0,1])])
def test_unsupported_components_do_not_invalidate_model(y,p,classes):
    values = build(y,p,classes)
    assert all(component['status']=='unavailable' and component['reason'] and component['plot'] is None for component in values.values())


def test_strict_selection_and_worst_numeric_table_wire_projection():
    huge = '1'+'0'*308
    rows = [{'rank':i,'residual_text':huge,'residual_status':'finite','private_row': 'secret'} for i in range(200)]
    source = {'method':'ridge','diagnostics':{'residual_qq':{'status':'available','reason':None,
        'plot':{'kind':'scatter','data':[{'x':0,'y':1,'source_row':'secret'}]},'metrics':[],
        'tables':[{'title':'Residual quantiles','columns':['rank','residual_text','residual_status','private_row'],'rows':rows}],
        'receipt':{'evaluation_rows':200,'private_keys':['secret']},'evaluation':{'test_rows':200,'rows':['secret']},'notes':[]}}}
    original = copy.deepcopy(source)
    projected = diagnostic_projection(source,'residual_qq',for_agent=True)
    assert len(json.dumps(projected))<64000 and 'secret' not in json.dumps(projected)
    assert 'plot' not in projected and projected['table_summary']['tables'][0]['source_rows']==200
    public = diagnostic_projection(source,'residual_qq',view='plot')
    assert public['plot']['data']==[{'x':0,'y':1}] and 'diagnostics' not in public
    assert public['diagnostic_key']=='residual_qq' and public['diagnostic_receipt']=={'evaluation_rows':200}
    assert source == original
    for key in ('unknown','reliability'):
        with pytest.raises(HTTPException):select_diagnostic(source,key)
    with pytest.raises(HTTPException):select_diagnostic(source,'residual_qq',view='table',table_index=1)
    source['diagnostics']['residual_qq']['status']='unavailable'
    with pytest.raises(HTTPException):select_diagnostic(source,'residual_qq')
