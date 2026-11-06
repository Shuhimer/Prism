"""Preview and transactionally detach visualization references before dataset trashing."""
import hashlib
import json
from fastapi import HTTPException
from . import assets, accounts, activity
from .cluster.context import identity, enabled
from .dataset_dependencies import source_ids


def plan(conn, kind, identifier, cascade=False):
    accounts.require_admin_in(conn)
    targets = [identifier]
    if kind == 'managed_source':
        state = assets.source(conn, identifier)
        targets += [row['version_id'] for row in assets.execute(conn,
            'SELECT version_id FROM prism_managed_versions WHERE workspace=? AND source_id=?',
            (identity().workspace, identifier)).fetchall()]
    else:
        assets.dataset(conn, identifier)
        state = {}
    dataset_table = 'prism_datasets' if enabled() else 'datasets'
    rows = assets.execute(conn, f'SELECT id,name,definition FROM {dataset_table}'+(' WHERE workspace=?' if enabled() else ''), (identity().workspace,) if enabled() else ()).fetchall()
    graph = {row['id']: {'id':row['id'],'name':row['name'],'inputs':source_ids(row['definition'])} for row in rows}
    historical_inputs = set()
    history_edges = {}
    for row in assets.execute(conn, "SELECT asset_id,content FROM prism_asset_versions WHERE workspace=? AND kind='dataset'", (identity().workspace,)).fetchall():
        content = json.loads(row['content']) if isinstance(row['content'],str) else row['content']
        history_edges.setdefault(row['asset_id'],set()).update(source_ids(content.get('definition', {})))
        if source_ids(content.get('definition', {})) & set(targets) and row['asset_id'] not in targets:
            historical_inputs.add(row['asset_id'])
    impacted = set(targets) | historical_inputs
    while True:
        added = {key for key,value in graph.items() if key not in impacted and (value['inputs'] | history_edges.get(key,set())) & impacted}
        if not added: break
        impacted.update(added)
    downstream = [{'id':key,'name':graph[key]['name'] if key in graph else key,'direct':bool(graph.get(key,{}).get('inputs',set()) & set(targets)), 'retained_history':key in historical_inputs} for key in sorted(impacted-set(targets))]
    upstream_ids = set().union(*(graph[key]['inputs'] for key in targets if key in graph))
    upstream = [{'id':key,'name':graph[key]['name'] if key in graph else key} for key in sorted(upstream_ids-set(targets))]
    if cascade:
        targets = sorted(impacted)
    matches = lambda value: any(assets.contains(value, target) for target in targets)
    linked = lambda widget: isinstance(widget,dict) and widget.get('datasetId') in targets
    table = 'prism_dashboards' if enabled() else 'prism_local_dashboards'
    boards = []
    from .dataset_model_deletion import referencing,active_reasons
    models=referencing(conn,targets) if cascade else []
    from .features.metrics.service import referencing as metric_references
    metrics=metric_references(conn,targets)
    reasons = ({'active_job'} if state.get('active_job') else set()) | active_reasons(conn,[m['id'] for m in models])
    for target in targets:
        reason=assets.reference_reason(conn,target,identifier if kind=='managed_source' else None,ignore_visual=True,ignore_inputs=True,ignore_models=cascade)
        if reason:reasons.add(reason)
    blocked = bool(reasons)
    denied = False
    for row in assets.execute(conn, f'SELECT id,name,widgets,revision FROM {table} WHERE workspace=?', (identity().workspace,)).fetchall():
        value = assets.decode(row)
        if any(linked(widget) for widget in value['widgets']):
            try: assets.board(conn, value['id'], 'edit', allow_deleted=True)
            except HTTPException:
                denied = True
                continue
            boards.append(value)
    histories = []
    for row in assets.execute(conn, "SELECT id,asset_id,content FROM prism_asset_versions WHERE workspace=? AND kind='dashboard'", (identity().workspace,)).fetchall():
        value = dict(row)
        content = json.loads(value['content']) if isinstance(value['content'], str) else value['content']
        if matches(content):
            try: assets.board(conn, value['asset_id'], 'edit', allow_deleted=True)
            except HTTPException:
                denied = True
                continue
            value['content'] = content
            histories.append(value)
    targets.sort(); boards.sort(key=lambda b:b['id']); histories.sort(key=lambda h:h['id'])
    signature = hashlib.sha256(json.dumps({'targets':targets,'boards':boards,'histories':histories,
        'models':models,'metrics':metrics,'reasons':sorted(reasons),'cascade':cascade,'blocked':blocked,'denied':denied,'downstream':downstream,'upstream':upstream}, sort_keys=True, default=str).encode()).hexdigest()
    summary = {'metrics':metrics,'models':[{'id':m['id'],'name':m['name']} for m in models],'blocking_reasons':sorted(reasons|({'permission'} if denied else set())),'targets':targets,'cascade':cascade,'token':signature,'boards':[{'id':b['id'],'name':b['name'],
        'widgets':sum(linked(w) for w in b['widgets'])} for b in boards],
        'downstream':downstream,'upstream':upstream,'history_count':len(histories),'blocked':blocked or denied,'permission_blocked':denied}
    return summary, boards, histories, matches, linked


def detach(conn, kind, identifier, token, cascade=False):
    summary, boards, histories, matches, linked = plan(conn, kind, identifier, cascade)
    if not token or token != summary['token']:
        raise HTTPException(409, '참조 상태가 변경되었습니다. 삭제 창을 다시 열어 확인하세요.')
    if summary['blocked']:
        raise HTTPException(409, 'SQL 원본·실행 중 작업 또는 편집 권한이 없는 참조는 자동 해제할 수 없습니다.')
    table = 'prism_dashboards' if enabled() else 'prism_local_dashboards'
    for value in boards:
        widgets = [w for w in value['widgets'] if not linked(w)]
        # Do not snapshot the old references back into history. The explicit option
        # intentionally removes these widgets from current AND retained versions.
        if enabled():
            from psycopg.types.json import Jsonb
            assets.execute(conn, f'UPDATE {table} SET widgets=?,revision=revision+1,actor=?,updated_at=now() WHERE workspace=? AND id=?',
                (Jsonb(widgets), identity().subject, identity().workspace, value['id']))
        else:
            assets.execute(conn, f'UPDATE {table} SET widgets=?,revision=revision+1,actor=?,updated_at=? WHERE workspace=? AND id=?',
                (json.dumps(widgets), identity().subject, activity.stamp(), identity().workspace, value['id']))
    for value in histories:
        content = value['content']
        content['widgets'] = [w for w in content.get('widgets', []) if not linked(w)]
        # Unrecognized legacy reference locations are not destructively rewritten.
        if matches(content): raise HTTPException(409, '이전 이력 형식의 참조를 자동 해제할 수 없습니다.')
        assets.execute(conn, 'UPDATE prism_asset_versions SET content=? WHERE workspace=? AND id=?',
            (json.dumps(content, ensure_ascii=False), identity().workspace, value['id']))
    if cascade:
        from .dataset_model_deletion import remove
        remove(conn,summary['models'])
        for model in summary['models']:
            accounts.audit(conn,model['id'],'model.delete',{'cascade_root':identifier})
    accounts.audit(conn, identifier, 'asset.detach_references', {'kind':kind,
        'dashboard_count':len(boards),'history_count':len(histories),'affected_datasets':[d['id'] for d in summary['downstream']]})
    return summary


def trash_descendants(conn, summary, root):
    """Keep snapshots and trash markers in the same transaction as reference removal."""
    deleted = []
    # Managed-source versions belong to their source lifecycle; only derived
    # datasets receive independent trash entries.
    for identifier in (item['id'] for item in summary['downstream']):
        if identifier == root or assets.hidden(conn, 'dataset', identifier):
            continue
        current = assets.dataset(conn, identifier)
        assets.snapshot(conn, 'dataset', identifier, current)
        assets.execute(conn, 'INSERT INTO prism_asset_trash VALUES (?,?,?,?,?,?)',
            (identity().workspace, 'dataset', identifier, current['name'], activity.stamp(), identity().subject))
        accounts.audit(conn, identifier, 'asset.delete', {'kind':'dataset','cascade_root':root})
        deleted.append(identifier)
    return deleted
