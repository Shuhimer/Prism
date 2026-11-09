"""Counterexamples for numerical invariants used by the external review runner."""
import sys
from pathlib import Path

import pandas as pd
import pytest

from app.analysis import AnalysisConfig

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.analysis_model_review.science import verify


def test_science_checker_rejects_wrong_pairwise_correlation_even_when_counts_match():
    frame = pd.DataFrame({'a': [1., 2., 3., 4.], 'b': [4., 3., 2., 1.]})
    spec = AnalysisConfig(method='correlation', correlation='pearson', features=['a', 'b'], execution_mode='exact')
    result = {
        'method': 'correlation', 'source_rows': 4, 'used_rows': 4, 'dropped_rows': 0,
        'tables': [
            {'title': '상관계수', 'rows': [{'column': 'a', 'a': 1., 'b': 1.}, {'column': 'b', 'a': 1., 'b': 1.}]},
            {'title': 'Pairwise observation counts', 'rows': [{'column': 'a', 'a': 4, 'b': 4}, {'column': 'b', 'a': 4, 'b': 4}]},
        ],
    }
    with pytest.raises(AssertionError, match='correlation'):
        verify(frame, spec, result)


def test_science_checker_rejects_wrong_grouped_test_p_value():
    frame = pd.DataFrame({'g': ['A']*4 + ['B']*4, 'x': [1., 2., 3., 4., 8., 9., 10., 11.]})
    spec = AnalysisConfig(method='ttest', group='g', features=['x'], execution_mode='exact')
    result = {'method': 'ttest', 'source_rows': 8, 'used_rows': 8, 'dropped_rows': 0,
              'metrics': [{'label': 'p-value', 'value': .5}]}
    with pytest.raises(AssertionError, match='p-value'):
        verify(frame, spec, result)

