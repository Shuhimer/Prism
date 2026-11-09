"""Full-source streamed preprocessing before moments, with bounded batches."""
import json
import math
import numpy as np
import pytest
from app import sql_analysis
from app.analysis import AnalysisConfig


def execute(method,magnitude):
    n=100005
    source=f'SELECT (CASE i%5 WHEN 0 THEN -1.0 WHEN 1 THEN -.5 WHEN 2 THEN 0.0 WHEN 3 THEN .5 ELSE 1.0 END)*({magnitude}::DOUBLE) AS x FROM range({n})t(i)'
    profile={'rows':n,'columns':[{'name':'x','dtype':'DOUBLE','numeric':True}]}
    spec=AnalysisConfig(method=method,features=['x'],execution_mode='exact',k=2,hyperparameters={'pca_components':1,'batch_size':2048,'kmeans_batch_passes':1,'seed':42})
    return sql_analysis._run('registered-source-review',spec,source_override=source,profile_override=profile)

@pytest.mark.parametrize('method',['kmeans','pca'])
def test_actual_large_streamed_training_is_invariant_to_extreme_units(method):
    ordinary,extreme=execute(method,'1.0'),execute(method,'1e308')
    for result in [ordinary,extreme]:
        assert result['source_rows']==result['used_rows']==100005
        assert result['training_rows']==100005
        assert all(metric['value'] is not None and math.isfinite(metric['value']) for metric in result['metrics'])
        receipt=result['preprocessing']
        assert receipt['kind']=='portable_affine_standardization' and receipt['streaming']
        assert receipt['fit_rows']==100005
        assert all(math.isfinite(v) for key in ['anchor','prescale','mean','scale'] for v in receipt[key])
        assert len(result['plot']['data'])==5000
        assert result['plot']['projection']['y_display_only']
        assert all(point['y']==0 for point in result['plot']['data'])
        json.dumps(result,allow_nan=False)
    assert extreme['preprocessing']['anchor']==[0.]
    assert extreme['preprocessing']['prescale']==[1e308]
    assert extreme['preprocessing']['mean'][0]==pytest.approx(0.,abs=1e-12)
    assert extreme['preprocessing']['scale'][0]==pytest.approx(np.sqrt(.5),rel=1e-12)
    left={metric['label']:metric['value'] for metric in ordinary['metrics']}
    right={metric['label']:metric['value'] for metric in extreme['metrics']}
    assert right==pytest.approx(left,rel=1e-10,abs=1e-10)
    if method=='pca':
        assert [point['x'] for point in extreme['plot']['data']]==pytest.approx([point['x'] for point in ordinary['plot']['data']],rel=1e-12,abs=1e-12)
