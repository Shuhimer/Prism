"""Upgrade only rounded legacy Decimal previews, retaining cached column statistics."""
from contextlib import nullcontext
import json
from ... import storage,engine
from ..datasets.statistics import local_lock


def needs_upgrade(profile):
    names={col['name'] for col in profile.get('columns',[]) if col['dtype'].strip().upper().startswith(('DECIMAL','NUMERIC','NUMBER'))}
    return any(isinstance(row.get(name),float) for row in profile.get('preview',[]) for name in names)


def ensure_decimal_preview(identifier,profile):
    if not needs_upgrade(profile):return profile
    from ...cluster.context import enabled,identity
    distributed=nullcontext()
    if enabled():
        from ...cluster import db
        distributed=db.dataset_statistics_lock(f'{identity().workspace}:statistics:{identifier}')
    with local_lock(identifier),distributed:
        if enabled():
            from ...cluster import repository
            current=repository.dataset_row(identifier)['profile'] or profile
        else:
            with storage.connect() as conn:row=conn.execute('SELECT profile_json FROM datasets WHERE id=?',(identifier,)).fetchone()
            current=json.loads(row[0]) if row and row[0] else profile
        if not needs_upgrade(current):return current
        selected,limit,metadata=engine.preview_window([col['name'] for col in current['columns']])
        with engine.session() as conn:
            conn.execute('SET threads=1');conn.execute('SET preserve_insertion_order=true')
            preview=engine.rows(conn,f'SELECT {",".join(engine.ident(name) for name in selected)} FROM ({engine.source(identifier)}) LIMIT {limit}',exact_decimals=True)
        updated={**current,**metadata,'preview':preview}
        if enabled():repository.upgrade_dataset_statistics(identifier,updated)
        else:
            with storage.connect() as conn:conn.execute('UPDATE datasets SET profile_json=? WHERE id=?',(json.dumps(updated,ensure_ascii=False,allow_nan=False),identifier))
        return updated
