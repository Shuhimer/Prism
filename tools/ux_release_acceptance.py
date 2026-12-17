"""Run current integrated UX contracts against one disposable built local API."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from browser_runtime import local_api
ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'.tools/acceptance/ux-release';output.mkdir(parents=True,exist_ok=True)
    env={**os.environ,'DATA_VIZ_MODE':'local','PRISM_STATIC_DIR':str(ROOT/'frontend/dist'),'POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1'}
    with tempfile.TemporaryDirectory(prefix='prism-ux-release-') as directory:
        env['DATA_VIZ_DATA_DIR']=directory
        with (output/'api.log').open('w') as log:
            with local_api(env, log, readiness='/api/me') as url:
                for script in ['distribution_scope_browser','ux_candidates_browser','ux_remaining_candidates_browser','service_ux_acceptance','loaded_ux_acceptance','table_interactions_acceptance','header_brush_acceptance','designer_layout_acceptance']:
                    subprocess.run([sys.executable,str(ROOT/f'tools/{script}.py'),'--url',url,'--output',str(output/script)],env=env,check=True)


if __name__=='__main__':main()
