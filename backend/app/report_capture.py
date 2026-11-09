"""Render the real report UI with in-process, permission-scoped data; no browser network."""
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlsplit,unquote
from fastapi import HTTPException
from . import storage,execution,accounts,analysis_runs,agent
from .charts import ChartConfig
from .query_models import TableQuery
from .cluster.context import identity,scope


def capture(board,theme='light',language=None,timezone=None):
    from playwright.sync_api import sync_playwright
    root=Path(os.environ.get('PRISM_STATIC_DIR','frontend/dist')).resolve()
    if not (root/'index.html').is_file():raise HTTPException(503,'보고서 렌더링용 프런트엔드 빌드가 없습니다.')
    widgets=[w for w in board['widgets'] if w.get('placed') is not False]
    if not widgets:raise HTTPException(422,'배치된 위젯이 없는 대시보드입니다.')
    if len(widgets)>80:raise HTTPException(422,'예약 보고서는 배치된 위젯을 80개까지 지원합니다.')
    who=identity();catalog=storage.catalog_path();ids={w['datasetId'] for w in widgets if w.get('kind','chart') in {'chart','analysis','table','agent'}}
    datasets={identifier:storage.get(identifier) for identifier in ids}
    pins=storage.capture_pins({'identifiers':list(ids)})
    # capture_pins understands named references; explicitly freeze managed snapshots.
    pins.update({key:value['version_id'] for key,value in datasets.items() if value.get('version_id')})
    profile=accounts.me();profile['preferences']={**profile['preferences'],'theme':theme,'auto_recommend':False,**({'language':language} if language else {}),**({'timezone':timezone} if timezone else {})}
    errors=[];requests=[]
    def serve(route):
        url=urlsplit(route.request.url);path=unquote(url.path)
        if url.hostname!='prism-report.invalid':route.abort();errors.append('외부 리소스는 보고서에 직접 포함할 수 없습니다. 이미지를 업로드해 주세요.');return
        try:
            if path.startswith('/api/'):
                with scope(who.subject,who.workspace),storage.use_catalog(catalog),storage.pin_scope(pins):
                    body=route.request.post_data_json or {} if route.request.method in {'POST','PUT','PATCH'} else {}
                    if path=='/api/capabilities':result={'mode':'cluster','shared_dashboards':True}
                    elif path=='/api/me':result=profile
                    elif path=='/api/language':result=profile['language_policy']
                    elif path=='/api/dashboards':result=[{**board,'widgets':widgets,'role':'viewer'}]
                    elif path in {'/api/shared-dashboards','/api/ai-models','/api/jobs'}:result=[]
                    elif path=='/api/relationships':
                        from .features.relationships import service
                        result=service.read().model_dump()
                    elif path=='/api/datasets':result=list(datasets.values())
                    elif path.startswith('/api/datasets/'):
                        parts=path.split('/');identifier=parts[3]
                        if identifier not in datasets:raise ValueError('Unbound dataset')
                        if len(parts)==4:result=datasets[identifier]
                        elif parts[4]=='chart':result=execution.chart(identifier,ChartConfig(**body))
                        elif parts[4]=='query':result=execution.query(identifier,TableQuery(**body))
                        elif parts[4]=='agent-insight':result=agent.insight(identifier,body)
                        else:raise ValueError('Unsupported report data route')
                    elif path.startswith('/api/agent-insights/'):
                        identifier=path.rsplit('/',1)[-1]
                        if not any(w.get('insightRunId')==identifier for w in widgets):raise ValueError('Unbound explanation')
                        result=agent.saved_insight(identifier)
                    elif path.startswith('/api/analysis-runs/'):
                        identifier=path.rsplit('/',1)[-1]
                        if not any(w.get('runId')==identifier for w in widgets):raise ValueError('Unbound analysis')
                        result=analysis_runs.get(identifier)
                    else:raise ValueError('Unsupported report route')
                requests.append(path)
                route.fulfill(status=200,content_type='application/json',body=json.dumps(result,ensure_ascii=False,allow_nan=False,default=str));return
            filename=root/('index.html' if path=='/' else path.lstrip('/'))
            if not filename.resolve().is_relative_to(root) or not filename.is_file():route.fulfill(status=404);return
            route.fulfill(status=200,content_type=mimetypes.guess_type(filename)[0] or 'application/octet-stream',body=filename.read_bytes())
        except Exception:
            errors.append('보고서 데이터 조회 실패');route.fulfill(status=422,content_type='application/json',body='{"detail":"보고서 데이터 조회 실패"}')
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('PRISM_CHROMIUM_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            page=browser.new_page(viewport={'width':1600,'height':1100},device_scale_factor=1,service_workers='block')
            page.add_init_script("window.__prismPendingReports=0;const originalFetch=window.fetch;window.fetch=(...args)=>{window.__prismPendingReports++;return originalFetch(...args).finally(()=>window.__prismPendingReports--);};")
            page.route('**/*',serve);page.on('pageerror',lambda _:errors.append('보고서 UI 렌더링 실패'))
            page.goto('http://prism-report.invalid/?view=report&board='+board['id'],wait_until='domcontentloaded',timeout=60000)
            if language or timezone:
                page.wait_for_function("expected=>(!expected.language||document.documentElement.lang===expected.language)&&(!expected.timezone||localStorage.getItem('prism.timezone')===expected.timezone)",arg={'language':language,'timezone':timezone},timeout=15000)
            page.wait_for_function("expected=>document.querySelectorAll('.canvas-item').length===expected && !!document.querySelector('.report-heading')",arg=len(widgets),timeout=15000)
            page.wait_for_function("expected=>{document.querySelectorAll('[data-chart-deferred=true]').forEach(e=>e.dispatchEvent(new Event('prism-render-chart')));return document.querySelectorAll('.chart-canvas').length>=expected && [...document.querySelectorAll('.chart-canvas')].every(e=>e.querySelector('canvas,svg')&&e.dataset.chartReady!=='false') && !document.querySelector('.loading') && window.__prismPendingReports===0;}",arg=sum(w.get('kind','chart')=='chart' for w in widgets),timeout=60000)
            page.evaluate('document.fonts.ready');page.wait_for_timeout(700)
            if errors or page.locator('.error-banner,.chart-error,.widget-error').count():raise HTTPException(422,'보고서 일부를 렌더링하지 못해 발송을 중단했습니다.')
            content=page.screenshot(type='png')
            if len(content)>10*1024**2:raise HTTPException(413,'보고서 이미지가 10 MiB를 초과합니다.')
            freshness=[{'name':d['name'],'status':d['managed_source']['status'],'last_success_at':d['managed_source'].get('last_success_at')} for d in datasets.values() if d.get('managed_source')]
            return content,freshness
        finally:browser.close()
