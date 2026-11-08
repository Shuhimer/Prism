"""Static lazy numeric-summary handlers, called after independent column batching.

These methods validate numeric measurements and collect bounded sufficient group
statistics. They are intentionally separate from categorical-pair execution.
"""
from importlib import import_module
from types import MappingProxyType

_MODULES=MappingProxyType({'welch_anova':'.welch_anova'})
NUMERIC_SUMMARY_METHODS=frozenset(_MODULES)


def get_handler(method):
    module=_MODULES.get(method)
    return import_module(module,__package__) if module is not None else None
