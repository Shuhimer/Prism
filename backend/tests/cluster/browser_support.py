"""Shared helpers for opt-in browsers against the disposable cluster."""
import os
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'tools'))
from browser_navigation import navigation_item


def seed_demo(context,base):
    headers={'Authorization':'Bearer '+os.environ['PRISM_TEST_TOKEN']}
    response=context.request.post(base+'/api/demo',headers=headers)
    assert response.status==202,response.text()
    job=response.json();deadline=time.monotonic()+90
    while job['status'] not in {'succeeded','failed','cancelled'}:
        assert time.monotonic()<deadline,'Demo fixture timed out'
        time.sleep(.2)
        job=context.request.get(base+'/api/jobs/'+job['id'],headers=headers).json()
    assert job['status']=='succeeded',job
