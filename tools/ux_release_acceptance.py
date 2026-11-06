"""Run current integrated UX contracts against one disposable built local API."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import httpx
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'.tools/acceptance/ux-release';output.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        browser_path=os.environ.get('PRISM_CHROMIUM_PATH') or pw.chromium.executable_path
    env={**os.environ,'PRISM_CHROMIUM_PATH':browser_path,'DATA_VIZ_MODE':'local','PRISM_STATIC_DIR':str(ROOT/'frontend/dist'),'POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1'}
    with tempfile.TemporaryDirectory(prefix='prism-ux-release-') as directory:
        env['DATA_VIZ_DATA_DIR']=directory
        with (output/'api.log').open('w') as log:
            process=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir',str(ROOT/'backend'),'--host','127.0.0.1','--port','18140'],env=env,stdout=log,stderr=log)
            try:
                with httpx.Client(trust_env=False) as client:
                    for _ in range(120):
                        try:
                            if client.get('http://127.0.0.1:18140/api/me').is_success:break
                        except httpx.HTTPError:pass
                        if process.poll() is not None:raise RuntimeError('Disposable API exited')
                        time.sleep(.25)
                    else:raise RuntimeError('Disposable API did not start')
                for script in ['distribution_scope_browser','ux_candidates_browser','ux_remaining_candidates_browser']:
                    subprocess.run([sys.executable,str(ROOT/f'tools/{script}.py'),'--url','http://127.0.0.1:18140','--output',str(output/script)],env=env,check=True)
            finally:
                process.terminate()
                try:process.wait(timeout=10)
                except subprocess.TimeoutExpired:process.kill();process.wait()


if __name__=='__main__':main()
