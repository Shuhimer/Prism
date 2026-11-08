"""Explicit lazy handlers for bounded regular ordered series, outside random adapters."""
from importlib import import_module
from types import MappingProxyType
_MODULES=MappingProxyType({'seasonal_decompose':'.seasonal_decomposition'})
ORDERED_METHODS=frozenset(_MODULES)

def get_handler(method):
    module=_MODULES.get(method)
    return import_module(module,__package__) if module is not None else None
