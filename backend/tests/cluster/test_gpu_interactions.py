import os
import sys
import subprocess
from pathlib import Path
from uuid import uuid4
import pytest
from ..support.cluster import wait


def test_gpu_dashboard_interactions(cluster):
    if os.environ.get('PRISM_BROWSER_TESTS')!='1': pytest.skip('Optional WebGL interaction browser')
    workspace='gpu-interaction-'+uuid4().hex
    with cluster['client'](workspace) as client:
        csv='x,y,size\n'+''.join(f'{i},{i},{i%40+1}\n' for i in range(5000))
        identifier=wait(client,client.post('/api/datasets',files={'file':('points.csv',csv.encode())}))['result']['dataset_id']
        board=uuid4().hex
        widgets=[{'id':uuid4().hex,'datasetId':identifier,'wide':False,'config':{'kind':kind,'title':kind,'x':'x','y':'y','size':'size','group':'','color':'#6c5ce7','aggregation':'sum','bins':15,'filter_column':'','filter_op':'contains','filter_value':''}} for kind in ['scatter','bubble']]
        response=client.put('/api/dashboards/'+board,json={'name':'GPU interaction','widgets':widgets})
        assert response.status_code==200,response.text
    result=subprocess.run([sys.executable,str(Path(__file__).with_name('browser_gpu_interactions.py'))],env={**os.environ,'PRISM_TEST_TOKEN':cluster['token'](workspace),'PRISM_TEST_BOARD':board},text=True,capture_output=True,timeout=180)
    assert result.returncode==0,result.stdout+result.stderr
    print(result.stdout)
