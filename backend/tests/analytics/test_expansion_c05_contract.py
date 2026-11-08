"""Native KS group identity, disclosed cohorts and independent batch evidence."""
import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.preflight import check
from app.features.analytics.aggregate_handlers import get_handler

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')


def spec(**changes):
    data={'method':'ks_2samp','features':['x'],'group':'g','hyperparameters':{'ks_alternative':'greater','ks_p_method':'exact'}}
    data.update(changes)
    return AnalysisConfig(**data)


@pytest.mark.parametrize('dtype,first,second',[
 ('BIGINT','2','10'),
 ('HUGEINT','9007199254740992','9007199254740993'),
 ('UHUGEINT','340282366920938463463374607431768211454','340282366920938463463374607431768211455'),
 ('DECIMAL(38,0)','99999999999999999999999999999999999998','99999999999999999999999999999999999999'),
 ('VARCHAR','01','1'),
 ('FLOAT','1.1','2.2'),
])
def test_preflight_and_execution_preserve_native_group_identity_and_direction(dtype,first,second):
    saved=storage.save('placeholder',pd.DataFrame({'x':[0.,1.],'g':['A','B']}))
    values=','.join([f"(0.,CAST('{first}' AS {dtype}))"]*3+[f"(1.,CAST('{second}' AS {dtype}))"]*3)
    source=f'SELECT x::DOUBLE x,g FROM (VALUES {values}) t(x,g)'
    profile={'rows':6,'columns':[{'name':'x','numeric':True,'dtype':'DOUBLE'},{'name':'g','numeric':dtype!='VARCHAR','dtype':dtype}]}
    request=spec(execution_mode='exact')
    before=check(saved['id'],request,source_override=source,profile_override=profile)
    assert before['valid'],before
    assert [g['label'] for g in before['group_counts']]==[first,second]
    result=sql_analysis._run(saved['id'],request,source_override=source,profile_override=profile)
    assert result['ks_test']['group_counts']==before['group_counts']
    assert result['plot']['distribution']['projection_warning'] is None
    assert result['ks_test']['statistic']==1 and result['ks_test']['statistic_sign']==1
    assert result['ks_test']['p_value']==pytest.approx(.05)
    # Explicit native dataframe parity, including exact unsigned128 and Decimal.
    from decimal import Decimal
    if dtype=='VARCHAR':a,b=first,second
    elif dtype=='FLOAT':a,b=np.float32(first),np.float32(second)
    elif dtype.startswith('DECIMAL'):a,b=Decimal(first),Decimal(second)
    else:a,b=int(first),int(second)
    frame=pd.DataFrame({'x':[0.]*3+[1.]*3})
    frame['g']=pd.Series([a]*3+[b]*3,dtype=np.float32 if dtype=='FLOAT' else object)
    direct=run(frame,request)
    assert direct['ks_test']['group_counts']==result['ks_test']['group_counts']
    assert direct['ks_test']['p_value']==result['ks_test']['p_value']


def test_single_constant_observation_per_group_valid_and_preflight_has_no_solver(monkeypatch):
    saved=storage.save('tiny',pd.DataFrame({'x':[2.,2.],'g':['A','B']}))
    from app.features.analytics import ks_two_sample
    monkeypatch.setattr(ks_two_sample,'run',lambda *a,**k:pytest.fail('preflight must not execute KS'))
    request=spec(execution_mode='sample',sample_size=5,hyperparameters={'ks_p_method':'asymp'})
    result=check(saved['id'],request)
    assert result['valid'] and result['valid_rows']==2
    assert [g['selected_rows'] for g in result['group_counts']]==[1,1]
    assert any('exact fallback' in warning for warning in result['warnings'])
    with pytest.raises(ValidationError):spec(hyperparameters={'ks_p_method':'unknown'})
    assert get_handler('ks_2samp') is None


def test_sample_group_count_table_and_batch_statuses_keep_original_cohort():
    saved=storage.save('batch',pd.DataFrame({'x':np.arange(12000,dtype=float),'constant':[2.]*12000,'bad':['text']*12000,'g':['A']*6000+['B']*6000}))
    request=spec(features=['x','constant','bad'],hyperparameters={'ks_p_method':'exact'})
    checked=check(saved['id'],request)
    result=sql_analysis.run(saved['id'],request)
    assert [item['status'] for item in result['column_results']]==['succeeded','succeeded','failed']
    rows=result['tables'][0]['rows']
    assert rows[0]['p_status']=='underflow' and rows[0]['p-value']==rows[0]['p-value (Holm)']==0
    assert rows[0]['requested_p_method']==rows[0]['actual_p_method']=='exact'
    assert 'source=6000, eligible=6000, selected=5000' in rows[0]['group_counts']
    for index in [0,1]:
        child=result['column_results'][index]['result']
        assert child['multiple_testing']['family_size']==3
        groups=child['ks_test']['group_counts']
        assert groups==checked['column_checks'][index]['group_counts']
        assert [g['selected_rows'] for g in groups]==[5000,5000]
        table=next(t for t in child['tables'] if t['title']=='Group observation counts')
        assert table['rows']==groups
        assert child['automatic_selection']['excluded_invalid_rows']==0
        assert child['automatic_selection']['unselected_eligible_rows']==2000


def test_float64_measurement_projection_is_explicit_when_precision_collapses():
    saved=storage.save('placeholder',pd.DataFrame({'x':[0.,1.],'g':['A','B']}))
    source="SELECT x,g FROM (VALUES (CAST('340282366920938463463374607431768211454' AS UHUGEINT),'A'),(CAST('340282366920938463463374607431768211455' AS UHUGEINT),'B')) t(x,g)"
    profile={'rows':2,'columns':[{'name':'x','numeric':True,'dtype':'UHUGEINT'},{'name':'g','numeric':False,'dtype':'VARCHAR'}]}
    request=spec(execution_mode='exact')
    before=check(saved['id'],request,source_override=source,profile_override=profile)
    result=sql_analysis._run(saved['id'],request,source_override=source,profile_override=profile)
    assert before['coordinate_type']=='float64' and before['projection_warning']
    assert result['ks_test']['coordinate_type']=='float64' and result['ks_test']['projection_warning']
    assert result['ks_test']['source_measurement_dtype']=='UHUGEINT'
    assert result['plot']['distribution']['projection_warning']
    assert result['ks_test']['statistic']==0
