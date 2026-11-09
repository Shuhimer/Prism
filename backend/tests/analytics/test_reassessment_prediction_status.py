"""Finite source inputs do not make an unrepresentable prediction valid."""
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from app import models


def test_output_keeps_rows_and_marks_unrepresentable_prediction_without_truncation(tmp_path):
    path=tmp_path/'input.parquet'
    pq.write_table(pa.table({'row':[1,2,3],'x':[1.,2.,None]}),path)
    legacy={'method':'regression','features':['x'],'parameters':{'coefficients':[1.e308],'intercept':0.}}
    output,names=models.write_output(path,legacy,'row')
    rows=pq.read_table(output).to_pylist()
    assert [row[names['status']] for row in rows]==['predicted','unrepresentable_prediction','invalid_features']
    assert rows[0][names['prediction']]==1.e308
    assert rows[1][names['prediction']] is None and rows[2][names['prediction']] is None
    assert [row['row'] for row in rows]==[1,2,3]


def test_zero_valid_rows_do_not_require_a_nonempty_preconditioning_matrix():
    for method,extra in [('kmeans',{'centers':[[0.],[1.]]}),('pca',{'components':[[1.]],'pca_mean':[0.]})]:
        artifact={'method':method,'parameters':{'mean':[0.],'scale':[1.],
            'preconditioning':{'anchor':[0.],'prescale':[1.]},**extra}}
        result=models.infer(artifact,np.empty((0,1)))
        assert all(len(values)==0 for values in result.values())
