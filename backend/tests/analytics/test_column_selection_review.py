"""Cross-layer selection caps and normality plots must match actual fitted cohorts."""
from pathlib import Path
import json
import re
from typing import get_args
import numpy as np
import pandas as pd
import pytest
from scipy import stats
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.feature_policy import feature_policy


def test_all_method_frontend_fallback_caps_match_backend_catalog():
    root=Path(__file__).resolve().parents[3]
    source=(root/'frontend/src/features/analytics/featureSelectionPolicy.ts').read_text()
    caps={key:int(value) for key,value in re.findall(r'(\w+):(\d+)',source.split('const limits:')[1].split(';')[0])}
    generated=json.loads((root/'frontend/src/features/analytics/analysisCatalog.generated.json').read_text())
    additional={method:spec['maximum_features'] for method,spec in generated['additional_methods'].items()}
    for method in get_args(AnalysisConfig.model_fields['method'].annotation):
        policy=feature_policy(method)
        frontend_limit=None if method=='descriptive' else additional.get(method,caps.get(method,30))
        assert frontend_limit==policy['maximum'],method


@pytest.mark.parametrize('execution_mode',['exact','sample'])
def test_normality_comparison_and_qq_use_identical_finite_cohort(tmp_path,monkeypatch,execution_mode):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    rng=np.random.default_rng(47)
    frame=pd.DataFrame({'normal':rng.normal(size=240),'skew':rng.exponential(size=240),'empty':np.nan,'constant':1.})
    frame.loc[:39,'skew']=np.nan
    source=storage.save('normality cohort',frame)
    spec=AnalysisConfig(method='normality',features=list(frame),execution_mode=execution_mode,sample_size=120)
    for result in [run(frame,spec),sql_analysis.run(source['id'],spec)]:
        assert len(result['tables'][0]['rows'])==4
        assert [entry['status'] for entry in result['column_results']]==['succeeded','succeeded','failed','failed']
        assert result['plot'] is None
        for entry in result['column_results'][:2]:
            child=entry['result'];plot=child['plot']
            assert plot['kind']=='qq'
            assert plot['qq']['valid_rows']==child['used_rows']
            assert len(plot['data'])==child['used_rows']
            measured=np.array([row['y'] for row in plot['data']])
            assert next(m['value'] for m in child['metrics'] if m['label']=='p-value')==pytest.approx(stats.shapiro(measured).pvalue)
            assert any(m['label']=='p-value (Holm)' for m in child['metrics'])
