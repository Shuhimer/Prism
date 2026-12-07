"""Start disposable local API and deterministic text provider for browser CI. Sends no mail."""
import argparse,json,os,socket,subprocess,sys,tempfile,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import httpx
from cryptography.fernet import Fernet
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument("--agent-only",action="store_true");parser.add_argument("--dataset-delete-only",action="store_true");parser.add_argument("--panels-only",action="store_true");parser.add_argument("--ux-only",action="store_true");parser.add_argument("--context-only",action="store_true");parser.add_argument("--preparation-ux-only",action="store_true");parser.add_argument("--models-only",action="store_true");parser.add_argument("--dashboard-ux-only",action="store_true");parser.add_argument("--workbench-only",action="store_true");parser.add_argument("--home-only",action="store_true");parser.add_argument("--agent-ui-only",action="store_true");options=parser.parse_args()
calls=0
class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):self.reply({'data':[{'id':'synthetic-text-model'}]} if self.path.endswith('/models') else {'calls':calls})
    def do_POST(self):
        global calls
        payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])));calls+=1
        messages=payload.get('messages',[])
        if any(m.get('role')=='system' and m.get('content','').startswith('Generate next user prompts for Prism') for m in messages):
            context=json.loads(messages[-1]['content']);name=context['context']['page']
            self.reply({'choices':[{'message':{'role':'assistant','content':json.dumps({'prompts':[f'Model suggestion for {name}',f'Follow-up after {len(context["history"])} turns']})}}]});return
        aliases={'차트 구현해줘':'qa:create chart','차트 제목을 변경해줘':'qa:edit chart'}
        command=next((m['content'] for m in reversed(messages) if m.get('role')=='user' and isinstance(m.get('content'),str) and (m['content'].startswith('qa:') or m['content'] in aliases)),None)
        command=aliases.get(command,command)
        if command=='qa:autonomous report':
            context=json.loads(next(m['content'].split('Untrusted screen context: ',1)[1] for m in messages if isinstance(m.get('content'),str) and m['content'].startswith('Untrusted screen context: ')))
            outputs=[m for m in messages if m.get('role')=='tool']
            ids=context.get('analysis_job_ids',[])
            if not outputs:
                self.reply({'choices':[{'message':{'role':'assistant','reasoning_content':'PRIVATE_TEST_REASONING','tool_calls':[{'id':'public-plan','type':'function','function':{'name':'plan_task','arguments':json.dumps({'steps':['Inspect dataset metadata','Run and verify statistics','Build charts and analysis dashboard']})}}]}}]});return
            outputs=[m for m in outputs if m.get('tool_call_id')!='public-plan']
            time.sleep(1)  # Allow the browser to observe real running-job progress.
            if not outputs:
                name='get_analysis_result' if ids else 'dataset_metadata'
                arguments={'job_id':ids[-1]} if ids else {'dataset_id':context['dataset_id'],'columns':['x','y']}
            elif not ids:
                name='run_analysis';arguments={'dataset_id':context['dataset_id'],'config':{'method':'descriptive','features':['x','y']},'filters':context.get('filters',[])}
            else:
                result=json.loads(outputs[-1]['content'])
                if result.get('status') in ('queued','running'):
                    # Analysis runs as a job; poll it the way a real model would before building the report.
                    self.reply({'choices':[{'message':{'role':'assistant','content':None,'tool_calls':[{'id':'autonomous-step','type':'function','function':{'name':'get_analysis_result','arguments':json.dumps({'job_id':result.get('id') or ids[-1]})}}]}}]});return
                assert result['status']=='succeeded' and result['tables'],result
                name='apply_visualization';arguments={'type':'dashboard','title':'Autonomous computed report','reason':'Based on completed statistics','dataset_id':context['dataset_id'],'charts':[{'kind':'bar','x':'group','y':'x','title':'Group totals'},{'kind':'scatter','x':'x','y':'y','title':'Relationship'}],'analysis_widgets':[{'job_id':ids[-1],'title':'Computed statistics','view':'table','table_index':0}]}
            self.reply({'choices':[{'message':{'role':'assistant','content':None,'tool_calls':[{'id':'autonomous-step','type':'function','function':{'name':name,'arguments':json.dumps(arguments)}}]}}]});return
        if command:
            if command=='qa:create chart' and not any(m.get('role')=='system' and m.get('content','').startswith('Execution check:') for m in messages):
                self.reply({'choices':[{'message':{'role':'assistant','content':'I created your chart.'}}]});return
            if messages[-1].get('role')=='tool':
                self.reply({'choices':[{'message':{'role':'assistant','content':'Requested workspace action prepared.'}}]});return
            context=json.loads(next(m['content'].split('Untrusted screen context: ',1)[1] for m in messages if isinstance(m.get('content'),str) and m['content'].startswith('Untrusted screen context: ')))
            chart={'kind':'bar','x':'group','y':'x','aggregation':'sum','title':'Agent requested chart'}
            proposal={'type':'chart','dataset_id':context['dataset_id'],'title':'Agent requested chart','reason':'Explicit user request','charts':[chart]}
            if command=='qa:edit chart':proposal.update(type='update_chart',charts=[{**context['chart'],'title':'Agent edited chart'}])
            if command=='qa:new dashboard':proposal.update(type='dashboard',title='Agent requested dashboard',charts=[chart,{**chart,'kind':'line','title':'Second chart'}])
            if command=='qa:update dashboard':proposal.update(type='update_dashboard',board_id=context['board_id'],revision=context['board']['revision'],title='Agent renamed dashboard',charts=[],widget_updates=[{'widget_id':context['board']['widgets'][0]['id'],'config':{**context['board']['widgets'][0]['config'],'title':'Updated dashboard chart'}}])
            if command=='qa:filter':proposal.update(type='set_filters',board_id=context['board_id'],revision=context['board']['revision'],charts=[],filters=[{'column':'group','operator':'in','values':['A']}])
            if command=='qa:stale':time.sleep(1)
            names=[tool['function']['name'] for tool in payload.get('tools',[])]
            tool='apply_visualization' if command!='qa:suggest' and 'apply_visualization' in names else 'propose_visualization'
            self.reply({'choices':[{'message':{'role':'assistant','content':None,'tool_calls':[{'id':'requested-action','type':'function','function':{'name':tool,'arguments':json.dumps(proposal)}}]}}]});return
        self.reply({'choices':[{'message':{'role':'assistant','content':'Saved synthetic explanation with recorded aggregate evidence.'}}],'usage':{'prompt_tokens':100,'completion_tokens':15,'total_tokens':115}})
    def reply(self,value):
        body=json.dumps(value).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)

with tempfile.TemporaryDirectory(prefix='prism-browser-ci-') as directory:
    provider=ThreadingHTTPServer(('127.0.0.1',0),Provider)
    thread=threading.Thread(target=provider.serve_forever,daemon=True);thread.start()
    listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen()
    url=f'http://127.0.0.1:{listener.getsockname()[1]}';provider_url=f'http://127.0.0.1:{provider.server_port}'
    env={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':directory,'PRISM_STATIC_DIR':str(ROOT/'frontend/dist'),'PRISM_AI_ALLOWED_HOSTS':'127.0.0.1','PRISM_AI_ENCRYPTION_KEY':Fernet.generate_key().decode(),'PRISM_AI_API_KEY':'synthetic-ci-key','PRISM_AI_BASE_URL':provider_url,'PRISM_AI_MODEL':'synthetic-text-model','POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1'}
    with (Path(directory)/'api.log').open('w') as log:
        process=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir',str(ROOT/'backend'),'--fd',str(listener.fileno())],pass_fds=(listener.fileno(),),env=env,stdout=log,stderr=log)
        listener.close()
        try:
            with httpx.Client(trust_env=False) as client:
                for _ in range(100):
                    if process.poll() is not None:raise RuntimeError('Disposable API exited during startup')
                    try:
                        if client.get(url+'/api/ready').status_code==200:break
                    except httpx.HTTPError:pass
                    time.sleep(.1)
                else:raise RuntimeError('Disposable API startup timed out')
            if options.home_only:
                subprocess.run([sys.executable,str(ROOT/'tools/home_browser.py'),'--url',url],check=True,env=env)
            elif options.preparation_ux_only:
                subprocess.run([sys.executable,str(ROOT/'tools/preparation_ux_browser.py'),'--url',url],check=True,env=env)
                subprocess.run([sys.executable,str(ROOT/'tools/preparation_types_browser.py'),'--url',url],check=True,env=env)
            elif options.context_only:
                subprocess.run([sys.executable,str(ROOT/'tools/context_interactions_browser.py'),'--url',url],check=True,env=env)
            elif options.ux_only:
                with httpx.Client(trust_env=False) as client:
                    rows='group,x,y,date\n'+''.join(f'{["A","B","C"][i%3]},{i+1},{i*2+3},2026-10-{i%28+1:02d}\n' for i in range(1200))
                    response=client.post(url+'/api/datasets',files={'file':('UX review.csv',rows,'text/csv')});response.raise_for_status()
                subprocess.run([sys.executable,str(ROOT/'tools/ux_review_browser.py'),'--url',url],check=True,env=env)
            elif options.panels_only:
                subprocess.run([sys.executable,str(ROOT/'tools/panels_browser.py'),'--url',url],check=True,env=env)
            elif options.dataset_delete_only:
                subprocess.run([sys.executable,str(ROOT/'tools/dataset_delete_browser.py'),'--url',url],check=True,env=env)
            elif options.dashboard_ux_only:
                subprocess.run([sys.executable,str(ROOT/'tools/dashboard_toolbar_browser.py'),'--url',url],check=True,env=env)
            elif options.workbench_only:
                subprocess.run([sys.executable,str(ROOT/'tools/workbench_browser.py'),'--url',url],check=True,env=env)
            elif options.models_only:
                subprocess.run([sys.executable,str(ROOT/'tools/model_registration_browser.py'),'--url',url,'--provider',provider_url],check=True,env=env)
            elif options.agent_ui_only:
                subprocess.run([sys.executable,str(ROOT/'tools/agent_error_browser.py'),'--url',url,'--output','/tmp/prism-agent-audit/chat/01-error.png'],check=True,env=env)
                subprocess.run([sys.executable,str(ROOT/'tools/agent_model_browser.py'),'--url',url],check=True,env=env)
            elif options.agent_only:
                subprocess.run([sys.executable,str(ROOT/'tools/agent_actions_browser.py'),'--url',url],check=True,env=env)
            else:
                subprocess.run([sys.executable,str(ROOT/'tools/improvement_browser.py'),'--url',url,'--provider',provider_url],check=True,env=env)
                subprocess.run([sys.executable,str(ROOT/'tools/ux_review_browser.py'),'--url',url],check=True,env=env)
                subprocess.run([sys.executable,str(ROOT/'tools/preparation_types_browser.py'),'--url',url],check=True,env=env)
                subprocess.run([sys.executable,str(ROOT/'tools/analysis_inputs_browser.py'),'--url',url],check=True,env=env)
                subprocess.run([sys.executable,str(ROOT/'tools/dataset_delete_browser.py'),'--url',url],check=True,env=env)
                subprocess.run([sys.executable,str(ROOT/'tools/model_registration_browser.py'),'--url',url,'--provider',provider_url],check=True,env=env)
                subprocess.run([sys.executable,str(ROOT/'tools/scatter_scope_browser.py'),'--url',url],check=True,env=env)
                subprocess.run([sys.executable,str(ROOT/'tools/agent_actions_browser.py'),'--url',url],check=True,env=env)
                subprocess.run([sys.executable,str(ROOT/'tools/column_search_browser.py'),'--url',url],check=True,env=env)
                subprocess.run([sys.executable,str(ROOT/'tools/sidebar_library_browser.py'),'--url',url],check=True,env=env)
        finally:
            process.terminate()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait()
            provider.shutdown();provider.server_close();thread.join(timeout=2)
