import pytest
from fastapi import HTTPException

from app.features.dashboards.policies import validate_canvas_layout, validate_canvas_widget
from app.cluster.shared_boards import sanitized


def test_canvas_content_and_layout_validation():
    valid = {'kind':'markdown','content':'# KPI\n**summary**','layout':{'x':-5000,'y':12000,'w':400,'h':220,'z':3}}
    assert validate_canvas_widget(valid)
    validate_canvas_layout(valid)
    for content in ('javascript:alert(1)', 'data:image/svg+xml;base64,PHN2Zz4='):
        with pytest.raises(HTTPException) as rejected:
            validate_canvas_widget({'kind':'image','content':content})
        assert rejected.value.status_code == 422
    for layout in ({'x':0,'y':0,'w':-1,'h':200,'z':1}, {'x':float('nan'),'y':0,'w':200,'h':200,'z':1}):
        with pytest.raises(HTTPException): validate_canvas_layout({'layout':layout})


def test_shared_canvas_presentation_contains_no_dataset_reference():
    board = {'grant_id':'grant-1','name':'shared','revision':2,'widgets':[
        {'id':'note','kind':'markdown','content':'# Public note','layout':{'x':10,'y':20,'w':300,'h':180,'z':2},'datasetId':'secret-dataset'}]}
    result = sanitized(board)
    assert result['widgets'] == [{'id':'note','kind':'markdown','layout':{'x':10,'y':20,'w':300,'h':180,'z':2},'content':'# Public note'}]
