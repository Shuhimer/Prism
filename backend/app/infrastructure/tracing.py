"""Correlation metadata and structured operational events."""
import json
import logging
import os
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from time import monotonic


@dataclass(frozen=True)
class RequestTrace:
    request_id: str | None = None
    route: str | None = None


_trace = ContextVar('request_trace', default=(RequestTrace(), None))
_log = logging.getLogger('prism.trace')
_log.setLevel(logging.INFO)
_log.propagate = False
# Bind to the original stream before Celery redirects stderr into logging.
_log.addHandler(logging.StreamHandler(sys.__stderr__))


def current_trace():
    trace, request_scope = _trace.get()
    if request_scope is None:
        return trace
    return RequestTrace(trace.request_id, getattr(request_scope.get('route'), 'path', None))


@contextmanager
def trace_scope(trace, request_scope=None):
    token = _trace.set((trace, request_scope))
    try:
        yield
    finally:
        _trace.reset(token)


def event(name, started, outcome, *, job_id=None, attempt=None, trace=None, **fields):
    if os.environ.get('PRISM_LOG_FORMAT') == 'legacy':
        return
    trace = trace if trace is not None else current_trace()
    _log.info('%s', json.dumps({
        'event': name,
        'request_id': trace.request_id,
        'route': trace.route,
        'job_id': job_id,
        'attempt': attempt,
        'duration_ms': round((monotonic() - started) * 1000, 3),
        'outcome': outcome,
        **fields,
    }, separators=(',', ':')))
