"""R05 new scientific questions introduced by the actual R04 peer fixes."""
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from app import storage
from app.main import app
from ..support.analysis_jobs import complete


def test_native_varying_bigint_pacf_reports_projected_constant_and_visible_warning(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'pacf-precision-review.sqlite')
    frame=pd.DataFrame({'time':range(8),'measure':pd.Series([10**16+i%2 for i in range(8)],dtype='int64')})
    assert frame.measure.nunique()==2
    with TestClient(app) as client:
        dataset=storage.save('native varying integer measurement',frame)['id']
        response=client.post(f'/api/datasets/{dataset}/chart',json={'kind':'pacf','x':'time','y':'measure','pacf_lags':4})
        assert response.status_code==200,response.text
        result=response.json();receipt=result['pacf']
        assert receipt['status']=='unavailable_constant'
        assert receipt['projection_warning'] and receipt['cohort']['projection_warning']
        assert 'Float64' in receipt['measurement_basis'] and 'projected' in receipt['measurement_basis']
        assert all(row['value'] is None for row in result['data'])
        assert result['selections']==[]


def test_restored_metric_position_contract_does_not_change_named_applied_ci(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'mean-compat-science.sqlite')
    frame=pd.DataFrame({'a':[1.,3.,5.,8.,9.,12.],'b':[0.,1.,3.,3.,6.,9.],'g':['A']*3+['B']*3})
    with TestClient(app) as client:
        dataset=storage.save('legacy ordering new interval evidence',frame)['id']
        for method in ['onesample_t','paired_t','ttest']:
            config={'method':method,'features':['a','b'] if method=='paired_t' else ['a'],'confidence_level':.93}
            if method=='ttest':config['group']='g'
            result=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json=config))['result']['analysis']
            receipt=result['mean_inference'];metrics=result['metrics']
            expected=['Mean effect','CI lower','CI upper','t','p-value'] if method=='onesample_t' else ['t','p-value']
            assert [metric['label'] for metric in metrics[:len(expected)]]==expected
            assert receipt['confidence_level']==.93
            assert {metric['label']:metric['value'] for metric in metrics}['CI lower']==receipt['ci_lower']
            assert {metric['label']:metric['value'] for metric in metrics}['CI upper']==receipt['ci_upper']
            table=next(table for table in result['tables'] if table['title']=='Mean inference')
            if method=='ttest':
                row=table['rows'][0]
                assert row['difference']==receipt['estimate'] and row['degrees_of_freedom']==receipt['df']
