"""Isolated registry/credential doubles for driver and scheduling contract tests.

Registry persistence is exercised separately by test_connection_registry. Environment
references here are fixture secrets only; the application never reads connector config
or connection credentials from environment variables.
"""
import os
from app.features.connections import repository as registry

def configure_connectors(monkeypatch, entries):
    values={alias:{**entry,'_registry_alias':alias,'resource_id':entry.get('resource_id') or entry.get('dsn_env') or entry.get('jdbc_url_env') or alias} for alias,entry in entries.items()}
    monkeypatch.setattr(registry,'runtime_entries',lambda:values)
    monkeypatch.setattr(registry,'get',lambda alias:{'enabled':1,'fixture':values[alias]})
    monkeypatch.setattr(registry,'decrypt',lambda row:{key[:-4]:os.environ.get(value,'') for key,value in row['fixture'].items() if key.endswith('_env')})

    from contextlib import contextmanager
    from pathlib import Path
    from urllib.parse import unquote
    from sqlalchemy.engine import make_url
    from app.features.connections import files
    for alias,entry in values.items():
        if entry['kind'] in files.KINDS:entry['_database_file']={'fixture_alias':alias}
    @contextmanager
    def resolve(descriptor):
        entry=values[descriptor['fixture_alias']]
        name=make_url(os.environ[entry['dsn_env']]).database
        yield Path(unquote(name.removeprefix('file:')))
    monkeypatch.setattr(files,'resolve',resolve)
