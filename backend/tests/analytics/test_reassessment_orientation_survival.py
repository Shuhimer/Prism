"""Independent event-orientation and unchanged Kaplan–Meier risk arithmetic."""
import json

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from app.analysis import AnalysisConfig, run
from app.features.analytics.classifier_diagnostics import build
from app.features.analytics.classifier_orientation import orientation


def test_explicit_first_class_matches_independent_probability_metrics():
    labels=['event','no_event']
    actual=np.array(['event']*2+['no_event']*8)
    score=np.array([.8,.7,.9,.6,.5,.4,.3,.2,.1,0.])
    probabilities=np.column_stack([1-score,score]);original=probabilities.copy()
    explicit=build(actual,probabilities,labels,positive_class='event')
    default=build(actual,probabilities,labels)
    y=(actual=='event').astype(int)
    assert explicit['roc']['metrics'][0]['value']==roc_auc_score(y,1-score)
    assert explicit['precision_recall']['metrics'][0]['value']==average_precision_score(y,1-score)
    assert explicit['reliability']['metrics'][0]['value']==brier_score_loss(y,1-score)
    assert explicit['reliability']['receipt']['prevalence']==.2
    assert default['reliability']['receipt']['prevalence']==.8
    assert explicit['precision_recall']['metrics'][0]['value']!=default['precision_recall']['metrics'][0]['value']
    for component in explicit.values():
        assert component['receipt']['positive_class']=='event' and component['receipt']['negative_class']=='no_event'
        assert component['receipt']['probability_column']==0 and component['receipt']['positive_class_source']=='explicit'
    assert np.array_equal(original,probabilities)
    assert orientation(['','no_event'],'')['probability_column']==0
    with pytest.raises(HTTPException):orientation(labels,'stale')
    with pytest.raises(HTTPException):orientation(['A','B','C'],'A')


def test_km_step_baseline_risks_and_censor_marks_match_hand_calculation():
    frame=pd.DataFrame({'duration':[1,2,2,3,4,4],'event':[1,1,0,0,1,0]})
    result=run(frame,AnalysisConfig(method='kaplan_meier',target='duration',event_column='event'))
    rows=result['tables'][0]['rows']
    assert [row['time'] for row in rows]==[1,2,3,4]
    assert [row['at_risk'] for row in rows]==[6,5,3,2]
    assert [row['events'] for row in rows]==[1,1,0,1]
    assert [row['censored'] for row in rows]==[0,1,1,1]
    assert [row['survival'] for row in rows]==pytest.approx([5/6,2/3,2/3,1/3])
    plot=result['plot'];assert plot['kind']=='line' and plot['step']=='end'
    assert plot['data'][0]['x']==0 and plot['data'][0]['value']==1 and plot['data'][0]['at_risk']==6
    assert [mark['time'] for mark in plot['censor_marks']]==[2,3,4]
    assert [mark['y'] for mark in plot['censor_marks']]==pytest.approx([2/3,2/3,1/3])
    assert sum(mark['count'] for mark in plot['censor_marks'])==3
    receipt=result['survival']
    assert receipt['events']==receipt['censored']==3 and receipt['used_rows']==6
    assert receipt['tie_rule']=='events_before_censoring' and receipt['confidence_band']=='not_computed'


def test_km_full_estimation_before_endpoint_preserving_display_caps():
    n=12000
    result=run(pd.DataFrame({'duration':np.arange(1,n+1),'event':np.arange(n)%2}),
        AnalysisConfig(method='kaplan_meier',target='duration',event_column='event'))
    receipt=result['survival'];plot=result['plot']
    assert receipt['used_rows']==n and receipt['events']==receipt['censored']==n//2
    assert receipt['full_time_points']==n and receipt['curve_population_points']==n+1
    assert len(plot['data'])==5000 and plot['data'][0]['time']==0 and plot['data'][-1]['time']==n
    assert receipt['omitted_curve_points']==n+1-5000 and receipt['display_thinned']
    assert len(plot['censor_marks'])==1000 and receipt['omitted_censor_time_points']==5000
    assert receipt['displayed_censored_rows']+receipt['omitted_censored_rows']==receipt['censored']
    assert result['tables'][0]['rows'][-1]['time']==n


def test_km_extreme_durations_have_finite_render_coordinates_and_raw_time():
    result=run(pd.DataFrame({'duration':[1e307,2e307,3e307,5e307,8e307,1e308],'event':[1,0,1,0,1,0]}),
        AnalysisConfig(method='kaplan_meier',target='duration',event_column='event'))
    assert result['survival']['time_coordinate_scale']==1e308
    assert result['plot']['data'][-1]['x']==1 and result['plot']['data'][-1]['time']==1e308
    assert result['plot']['data'][-1]['time_text']=='1e+308'
    json.dumps(result,allow_nan=False)
