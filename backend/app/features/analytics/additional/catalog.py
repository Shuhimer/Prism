"""Trusted method descriptors; names never become arbitrary import paths."""
import json
from pathlib import Path
from types import MappingProxyType

METHODS=MappingProxyType(json.loads(Path(__file__).with_name('catalog.json').read_text()))
SUPERVISED=frozenset(key for key,spec in METHODS.items() if spec['family'] in {'regression','classification'})
TARGETED=frozenset(key for key,spec in METHODS.items() if spec['family'] in {'regression','classification','mixed','feature_selection','optimization'})
CLASSIFIERS=frozenset(key for key,spec in METHODS.items() if spec['family']=='classification')
GROUPED=frozenset(key for key,spec in METHODS.items() if spec['family'] in {'grouped','mixed'})
FORECASTS=frozenset(key for key,spec in METHODS.items() if spec['family']=='forecast')
INDEPENDENT=frozenset(key for key,spec in METHODS.items() if spec['family'] in {'independent','grouped'})

def get_spec(method):return METHODS.get(method)


def uses_pairwise_mutual_information(request):
    return request.method == 'mutual_information' and (
        request.algorithm_parameters.get('predictor_scope') == 'all_numeric'
        or len(request.features) > METHODS['mutual_information']['shared_cohort_maximum_features']
    )
