"""Private-build, disposable real API fixture for domain 11/22–26 audit cases."""
from contextlib import contextmanager
from pathlib import Path
import os,socket,subprocess,sys,tempfile,time
import httpx
ROOT=Path(__file__).resolve().parents[1]
DIST=Path(os.environ.get('PRISM_REVIEW_STATIC_DIR','/tmp/audit36-visual-dist'))

@contextmanager
def server(output):
 output=Path(output);output.mkdir(parents=True,exist_ok=True)
 if not (DIST/'index.html').exists():raise RuntimeError('Build the private visual audit frontend first')
 with tempfile.TemporaryDirectory(prefix='prism-audit36-visual-') as data:
  listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen();url=f'http://127.0.0.1:{listener.getsockname()[1]}'
  env={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':data,'PRISM_STATIC_DIR':str(DIST),'POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','NO_PROXY':'127.0.0.1,localhost','no_proxy':'127.0.0.1,localhost'}
  for key in ['PRISM_AI_API_KEY','PRISM_AI_BASE_URL','PRISM_AI_MODEL']:env.pop(key,None)
  with (output/'api.log').open('w') as log:
   process=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir',str(ROOT/'backend'),'--fd',str(listener.fileno())],env=env,pass_fds=[listener.fileno()],stdout=log,stderr=subprocess.STDOUT);listener.close()
   try:
    with httpx.Client(trust_env=False,timeout=5) as client:
     for _ in range(200):
      if process.poll() is not None:raise RuntimeError('Audit API exited before startup')
      try:
       if client.get(url+'/api/ready').status_code==200:break
      except httpx.HTTPError:pass
      time.sleep(.1)
     else:raise RuntimeError('Audit API startup timed out')
    yield url
   finally:
    process.terminate()
    try:process.wait(timeout=10)
    except subprocess.TimeoutExpired:process.kill();process.wait()

def profile(api,**preferences):
 value=api.get('/api/me').json();value['preferences'].update({'language':'ko','theme':'light','auto_recommend':False,**preferences})
 result=api.patch('/api/me',json={key:value[key] for key in ['display_name','preferences','revision']});result.raise_for_status()
