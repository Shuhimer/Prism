"""Dashboard read/write use cases, including restored revision validation."""
import json
from fastapi import HTTPException
from ... import storage, assets, agent, analysis_runs
from ...charts import ChartConfig
from ...cluster.context import enabled
from ...cluster import repository as cluster_jobs
from .schemas import BoardBody
from .policies import validate_canvas_layout, validate_canvas_widget, validate_widget_config


def get_dashboards():
    if not enabled():return assets.local_boards()
    return cluster_jobs.default_dashboard()


def put_dashboard(identifier: str, body: BoardBody):
    identifiers = [widget.get('id') for widget in body.widgets]
    if any(not isinstance(value, str) or not value for value in identifiers) or len(set(identifiers)) != len(identifiers):
        raise HTTPException(422, '위젯 ID는 비어 있거나 중복될 수 없습니다.')
    if len(json.dumps(body.widgets, ensure_ascii=False).encode('utf-8')) > 4*1024*1024:
        raise HTTPException(413, '대시보드 저장 크기 4 MiB를 초과했습니다.')
    for widget in body.widgets:
        from ..analytics.diagnostic_contract import widget_diagnostic_key
        widget_diagnostic_key(widget)
        if widget.get('diagnosticKey') is not None and widget.get('kind') != 'analysis':
            raise HTTPException(422, 'Saved diagnostic selection requires an analysis widget.')
        validate_widget_config(widget)
        if 'placed' in widget and type(widget['placed']) is not bool: raise HTTPException(422, '객체 배치 상태를 확인해 주세요.')
        if 'showTitle' in widget and type(widget['showTitle']) is not bool: raise HTTPException(422, 'Widget title visibility must be boolean.')
        if 'receiveLinkedFilters' in widget and type(widget['receiveLinkedFilters']) is not bool: raise HTTPException(422, 'Widget filter reception must be boolean.')
        validate_canvas_layout(widget)
        if validate_canvas_widget(widget): continue
        if not isinstance(widget.get('datasetId'),str) or not isinstance(widget.get('id'),str): raise HTTPException(422,'차트의 데이터셋과 ID를 확인해 주세요.')
        if widget.get('kind') == 'agent':
            try: agent.InsightRequest(columns=widget.get('agentColumns', []), prompt=widget.get('agentPrompt', 'Explain the selected statistics and current filters.'))
            except ValueError as exc: raise HTTPException(422, 'AI 위젯 열과 프롬프트를 확인해 주세요.') from exc
            agent.validate_columns(widget['datasetId'], widget.get('agentColumns', []))
            if widget.get('insightRunId'):
                saved = agent.saved_insight(widget['insightRunId'])
                if saved.get('scope',{}).get('dataset_id') != widget['datasetId']: raise HTTPException(422,'Explanation dataset mismatch.')
            title = widget.get('config', {}).get('title') if isinstance(widget.get('config'), dict) else None
            if not isinstance(title, str) or not 1 <= len(title) <= 120: raise HTTPException(422, 'AI 위젯 제목을 확인해 주세요.')
            continue
        if widget.get('kind') == 'table':
            columns = widget.get('tableColumns')
            if not isinstance(columns, list) or not 1 <= len(columns) <= 12 or any(not isinstance(name, str) or not name for name in columns) or len(set(columns)) != len(columns):
                raise HTTPException(422, '표에 표시할 열을 1~12개 선택해 주세요.')
            available = {column['name'] for column in storage.get(widget['datasetId'])['columns']}
            if any(name not in available for name in columns): raise HTTPException(422, '표시할 열이 데이터셋에 없습니다.')
            title = widget.get('config', {}).get('title') if isinstance(widget.get('config'), dict) else None
            if not isinstance(title, str) or not 1 <= len(title) <= 120: raise HTTPException(422, '표 제목을 확인해 주세요.')
            continue
        if widget.get('kind') == 'analysis':
            if not isinstance(widget.get('runId'), str) or not widget['runId']:
                raise HTTPException(422, '저장된 분석 실행을 선택해 주세요.')
            run = analysis_runs.get(widget.get('runId', ''))
            if run['result'].get('dataset_id') != widget['datasetId']:
                raise HTTPException(422, '분석 실행의 데이터셋이 일치하지 않습니다.')
            if widget.get('view', 'summary') not in {'summary', 'plot', 'table'}:
                raise HTTPException(422, '분석 위젯 종류를 확인해 주세요.')
            from ..analytics.column_batches import select_result
            selected_result=select_result(run['result'],widget.get('columnIndex'))
            from ..analytics.diagnostic_contract import select_diagnostic
            selected_result=select_diagnostic(selected_result,widget.get('diagnosticKey'),
                view=widget.get('view','summary'),table_index=widget.get('tableIndex',0))
            if widget.get('view') == 'plot' and not selected_result.get('plot'):
                raise HTTPException(422, '이 분석에는 그림이 없습니다.')
            index = widget.get('tableIndex', 0)
            if widget.get('view') == 'table' and (type(index) is not int or not 0 <= index < len(selected_result['tables'])):
                raise HTTPException(422, '분석 테이블을 확인해 주세요.')
        elif widget.get('kind', 'chart') != 'chart':
            raise HTTPException(422, '지원하지 않는 위젯입니다.')
        try:
            chart=ChartConfig(**widget.get('config',{}))
            if chart.metric:agent.validate_chart(widget['datasetId'],chart)
        except ValueError as exc: raise HTTPException(422,'차트 설정을 확인해 주세요.') from exc
    return cluster_jobs.save_dashboard(identifier,body.name,body.widgets,body.revision) if enabled() else assets.save_local(identifier,body.name,body.widgets,body.revision)
