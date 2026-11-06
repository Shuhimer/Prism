"""Render the production task-history component with stub callbacks and HTTP fixtures."""
import functools,json,subprocess,tempfile,threading
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='prism-task-history-') as directory:
 out=Path(directory)
 entry="""import React from 'react';import {createRoot} from 'react-dom/client';import {AgentTaskHistory} from './src/features/ai/AgentTaskHistory';
window.actions=[];createRoot(document.getElementById('root')).render(<AgentTaskHistory busy={false} onOpen={r=>{window.actions.push('open:'+r.id)}} onCancel={r=>{window.actions.push('cancel:'+r.id)}} onResume={r=>{window.actions.push('resume:'+r.id)}} onDelete={r=>{window.actions.push('delete:'+r.id)}}/>);"""
 script="import {build} from 'esbuild';await build({stdin:{contents:"+json.dumps(entry)+",resolveDir:process.cwd(),loader:'tsx'},bundle:true,format:'esm',jsx:'automatic',define:{'import.meta.glob':'__prismGlob'},banner:{js:'const __prismGlob=()=>({});'},outdir:"+json.dumps(str(out))+",entryNames:'app',loader:{'.css':'css'}});"
 subprocess.run(['node','--input-type=module','-e',script],cwd=root/'frontend',check=True,capture_output=True)
 (out/'index.html').write_text('<html lang="en"><head><link rel="stylesheet" href="/app.css"></head><body style="width:400px"><div id="root"></div><script type="module" src="/app.js"></script></body></html>')
 class Handler(SimpleHTTPRequestHandler):
  def log_message(self,*args):pass
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(out)));threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(locale='en-US');errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
   states=['running','waiting_user','ready','completed','paused'];runs=[{'id':state,'state':state,'request':{'message':'Goal '+state},'reply':{},'updated_at':'2026-11-06T00:00:00Z'} for state in states];calls=[];status=[200]
   def listing(r):
    calls.append(True);r.fulfill(status=status[0],json={'runs':runs} if status[0]==200 else {'detail':'Not allowed'})
   p.route('**/api/agent/runs',listing);p.goto(f'http://127.0.0.1:{server.server_port}/');expect(p.get_by_text('Recent agent tasks',exact=True)).to_be_visible();assert not calls
   p.locator('summary').click();expect(p.locator('[data-run-id]')).to_have_count(5)
   active=p.locator('[data-run-id="running"]');expect(active.get_by_role('button',name='Delete task history')).to_have_count(0);active.get_by_role('button',name='View progress').click();expect(p.locator('[data-run-id]')).to_have_count(5)
   active.get_by_role('button',name='Stop task').click()
   completed=p.locator('[data-run-id="completed"]');completed.get_by_role('button',name='Delete task history',exact=True).click();expect(completed.get_by_text('Delete this task history? Created datasets and dashboards are kept.')).to_be_visible();completed.get_by_role('button',name='Delete history',exact=True).click()
   paused=p.locator('[data-run-id="paused"]');paused.get_by_role('button',name='Open task',exact=True).click();assert p.evaluate('window.actions.at(-1)')=='open:paused';paused.get_by_role('button',name='Resume task',exact=True).click();paused.get_by_role('button',name='Stop task',exact=True).click()
   assert p.evaluate('window.actions')==['open:running','cancel:running','delete:completed','open:paused','resume:paused','cancel:paused']
   status[0]=403;p.get_by_role('button',name='Refresh task history').click();expect(p.get_by_role('alert')).to_have_text('Task history is unavailable for this account or workspace.');expect(p.locator('[data-run-id]')).to_have_count(0)
   status[0]=404;p.get_by_role('button',name='Refresh task history').click();expect(p.get_by_role('alert')).to_have_text('Task history is unavailable on this server.')
   assert not errors,errors;b.close();print('PASS lazy list, active actions, protected delete confirmation, 403/404 clear history')
 finally:server.shutdown();server.server_close()
