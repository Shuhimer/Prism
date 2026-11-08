"""Numeric category codes keep group semantics without mutating source types."""
import numpy as np
import pandas as pd
import pytest
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.preflight import check

@pytest.fixture
def grouped(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'numeric-groups.sqlite')
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    rng=np.random.default_rng(52)
    codes=(np.arange(90)%2).astype(float);codes[-3:]=np.nan
    frame=pd.DataFrame({'value':rng.normal(size=90)+np.nan_to_num(codes),'code':codes})
    return frame,storage.save('Numeric group codes',frame)

@pytest.mark.parametrize('engine',['polars','duckdb'])
@pytest.mark.parametrize('method',['ttest','anova','mannwhitney','kruskal','levene'])
def test_numeric_group_codes_validate_and_execute(grouped,monkeypatch,engine,method):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    _,dataset=grouped
    assert next(c for c in dataset['columns'] if c['name']=='code')['numeric']
    request=AnalysisConfig(method=method,features=['value'],group='code')
    validation=check(dataset['id'],request)
    assert validation['valid'],validation
    result=sql_analysis.run(dataset['id'],request)
    assert result['used_rows']==87
    assert result['metrics'] and all(m['value'] is not None for m in result['metrics'])

@pytest.mark.parametrize('method',['ttest','anova','levene'])
def test_direct_frame_path_accepts_numeric_labels(grouped,method):
    frame,_=grouped
    result=run(frame,AnalysisConfig(method=method,features=['value'],group='code'))
    assert result['used_rows']==87


def test_group_cannot_be_its_own_measure(grouped):
    _,dataset=grouped
    validation=check(dataset['id'],AnalysisConfig(method='anova',features=['code'],group='code'))
    assert not validation['valid']
    assert any('different' in message for message in validation['errors'])
