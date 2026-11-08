"""Full-source numeric summary dispatch and descriptive-only Welch families."""
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.aggregate_handlers import get_handler as categorical_handler
from app.features.analytics.numeric_summary_handlers import get_handler
from app.features.analytics.preflight import check
from app.features.analytics.scope import policy

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')


def spec(**changes):
    values={'method':'welch_anova','features':['x'],'group':'g'}
    values.update(changes)
    return AnalysisConfig(**values)


def test_numeric_summary_family_is_separate_full_only_and_rejects_workflows_early(monkeypatch):
    assert categorical_handler('welch_anova') is None
    assert get_handler('welch_anova').__name__.endswith('.welch_anova')
    assert get_handler('ks_2samp') is None and get_handler('../../outside') is None
    assert policy(spec())=={'source_limit':None,'valid_limit':None,'sample_limit':None,'sampling':False,'streamed':True,'tuning_limit':None}
    saved=storage.save('ordinary',pd.DataFrame({'x':[1.,2.,3.,4.],'g':['A','A','B','B']}))
    from app.features.analytics import scenarios
    monkeypatch.setattr(scenarios,'saved_result',lambda *a,**k:pytest.fail('unsupported scenario must be rejected before old snapshot lookup'))
    cases=[{'execution_mode':'sample'},{'execution_mode':'latest'},{'persist_model':True},{'tuning':{'enabled':True}},{'scenario_run_id':'old','scenario':{'values':{'x':1.}}}]
    for change in cases:
        with pytest.raises(HTTPException):sql_analysis.run(saved['id'],spec(**change))


def test_full_group_summaries_never_load_raw_million_source_rows(monkeypatch):
    monkeypatch.setattr(sql_analysis,'run_frame',lambda *a,**k:pytest.fail('numeric summary hook must not materialize raw rows'))
    source="SELECT (1e16+2*(i%1024))::DOUBLE x,(i%20)::VARCHAR g FROM range(1000000) t(i)"
    profile={'rows':1000000,'columns':[{'name':'x','numeric':True,'dtype':'DOUBLE'},{'name':'g','numeric':False,'dtype':'VARCHAR'}]}
    result=sql_analysis._run('unused',spec(),source_override=source,profile_override=profile)
    assert result['source_rows']==result['used_rows']==1000000 and not result['sampled']
    assert result['welch_test']['group_count']==20 and result['welch_test']['test_status']=='computed'
    assert len(result['welch_test']['groups'])==20
    assert result['automatic_selection']['eligible_rows']==1000000
    assert sum(len(t['rows']) for t in result['tables'])==21
    assert result['plot'] is None


def test_offset_reference_is_invariant_and_sql_frame_agree():
    frame=pd.DataFrame({'x':[1e16,1e16+2,1e16+4,1e16+6],'g':['A','A','B','B']})
    saved=storage.save('offset',frame)
    sql=sql_analysis.run(saved['id'],spec())
    direct=run(frame,spec())
    for result in [sql,direct]:
        assert result['welch_test']['statistic']==pytest.approx(8.)
        assert result['welch_test']['df2']==pytest.approx(2.)
        assert result['welch_test']['p_value']==pytest.approx(.10557280900008413)
    assert sql['tables']==direct['tables']


def test_all_unavailable_columns_keep_group_descriptions_and_holm_family(monkeypatch):
    frame=pd.DataFrame({'constant':[1.]*6,'missing':[np.nan]*3+[1.,2.,3.],'short':[1.,np.nan,np.nan,2.,np.nan,np.nan],'g':['A']*3+['B']*3})
    saved=storage.save('descriptive-only',frame)
    request=spec(features=['constant','missing','short'])
    from scipy import stats
    monkeypatch.setattr(stats.f,'sf',lambda *a,**k:pytest.fail('unavailable tests and preflight must not call F survival'))
    before=check(saved['id'],request)
    assert before['valid'] and all(child['valid'] for child in before['column_checks'])
    result=sql_analysis.run(saved['id'],request)
    assert result['multiple_testing']=={'method':'Holm','family_size':3,'available_p_values':0,'status':'no_available_p_values'}
    assert all('Distribution plots' not in note for note in result['notes'])
    statuses=['unavailable_zero_variance','unavailable_group_size','unavailable_group_size']
    for entry,status,row in zip(result['column_results'],statuses,result['tables'][0]['rows']):
        child=entry['result'];receipt=child['welch_test']
        assert entry['status']=='succeeded' and receipt['test_status']==row['test_status']==status
        assert len(receipt['groups'])==2 and receipt['test_rows'] is None
        assert row['p-value'] is None and row['p-value (Holm)'] is None
        assert row['group_counts'] and child['multiple_testing']['family_size']==3
    assert result['column_results'][1]['result']['welch_test']['groups'][0]['n']==0


def test_partial_unavailable_child_remains_in_correction_family():
    saved=storage.save('mixed',pd.DataFrame({'x':[1.,2.,3.,4.,5.,6.],'constant':[1.]*6,'g':['A']*3+['B']*3}))
    result=sql_analysis.run(saved['id'],spec(features=['x','constant']))
    rows=result['tables'][0]['rows']
    assert rows[0]['test_status']=='computed' and rows[1]['test_status']=='unavailable_zero_variance'
    assert rows[0]['p-value (Holm)']==pytest.approx(min(1,2*rows[0]['p-value']))
    assert rows[1]['p-value (Holm)'] is None
    assert result['multiple_testing']['family_size']==2
