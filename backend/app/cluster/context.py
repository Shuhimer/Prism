from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Identity:
    subject: str = 'local'
    workspace: str = 'local'


@dataclass(frozen=True)
class Attempt:
    job_id: str
    fence: int
    result_id: str


_identity=ContextVar('prism_identity',default=Identity())
_attempt=ContextVar('prism_attempt',default=None)


def enabled(): return os.environ.get('DATA_VIZ_MODE','local')=='cluster'
def identity(): return _identity.get()
def attempt(): return _attempt.get()


@contextmanager
def scope(subject,workspace,job=None):
    who=_identity.set(Identity(subject,workspace));token=_attempt.set(job)
    try: yield
    finally: _attempt.reset(token);_identity.reset(who)
