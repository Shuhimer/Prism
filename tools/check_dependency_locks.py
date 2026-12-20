"""Fail before installation when declarations and shared lock pins drift."""
from pathlib import Path
import tomllib
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]

def pins(path):
    result = {}
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith('#'): continue
        if line.startswith('-r '):
            result.update(pins(path.parent / line[3:])); continue
        req = Requirement(line)
        exact = [s.version for s in req.specifier if s.operator == '==']
        if len(exact) != 1: raise ValueError(f'Unpinned dependency: {req.name}')
        result[canonicalize_name(req.name)] = exact[0]
    return result

def check():
    project = tomllib.loads((ROOT/'backend/pyproject.toml').read_text())['project']
    runtime = pins(ROOT/'backend/requirements-runtime.lock')
    dev = pins(ROOT/'backend/requirements-dev.lock')
    trino = pins(ROOT/"backend/requirements-trino.lock")
    for requirements, lock in [(project["optional-dependencies"]["trino"], trino), (project['dependencies'], runtime), (project['dependencies'] + project['optional-dependencies']['dev'], dev)]:
        for value in requirements:
            req = Requirement(value); version = lock.get(canonicalize_name(req.name))
            if not version or version not in req.specifier:
                raise ValueError(f'Missing or incompatible locked dependency: {req.name}')
    if any(dev.get(name) != version for name, version in runtime.items()):
        raise ValueError('Development and runtime pins diverge')
    if any(trino.get(name) != version for name, version in runtime.items()):
        raise ValueError('Trino and runtime pins diverge')
    print('Declared dependencies and shared lock pins agree')

if __name__ == '__main__': check()
