"""Executable dependency boundaries: prevent regression to test-order/import side effects."""
import ast
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]


def imports(path):
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node,ast.Import):yield from (alias.name for alias in node.names)
        elif isinstance(node,ast.ImportFrom):yield node.module or ''


def test_runtime_does_not_depend_on_tests_or_http_entrypoint():
    for path in (ROOT/'backend/app').rglob('*.py'):
        for module in imports(path):
            assert not module.startswith('tests.'),(path,module)
            if 'bootstrap' not in path.parts and path.name!='main.py':
                assert module not in {'main','app.main','bootstrap.application','app.bootstrap.application'},(path,module)


def test_reusable_test_helpers_live_outside_executable_test_modules():
    for folder in [ROOT/'backend/tests',ROOT/'tools']:
        for path in folder.rglob('*.py'):
            for module in imports(path):
                assert not any(part.startswith('test_') for part in module.split('.')),(path,module)


def test_visualization_does_not_import_legacy_aggregator():
    for path in (ROOT/'backend/app/features/visualization').glob('*.py'):
        assert 'sql_charts' not in set(imports(path)),path
