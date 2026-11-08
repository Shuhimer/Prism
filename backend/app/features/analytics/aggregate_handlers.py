"""Explicit lazy handlers for analyses that collect only bounded categorical counts.

Unknown methods fall through to the existing numeric dispatchers. Request strings
never become module paths; only these static entries can be imported.
"""
from importlib import import_module
from types import MappingProxyType

_MODULES=MappingProxyType({
    'chi_square':'.categorical',
    'mcnemar':'.mcnemar',
    'fisher_exact':'.fisher',
})
AGGREGATE_METHODS=frozenset(_MODULES)
SAMPLED_AGGREGATE_METHODS=frozenset({'fisher_exact'})


def get_handler(method):
    module=_MODULES.get(method)
    return import_module(module,__package__) if module is not None else None
