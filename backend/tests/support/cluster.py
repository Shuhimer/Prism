"""Polling helpers for real multi-process integration tests."""
import time
import pytest

def wait(client,response,timeout=90):
    assert response.status_code==202,response.text
    initial=response.json();deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        response=client.get('/api/jobs/'+initial['id']);assert response.status_code==200,response.text
        job=response.json()
        if job['status']=='failed': pytest.fail(str(job))
        if job['status']=='succeeded': return job
        time.sleep(.2)
    pytest.fail('Job timed out: '+str(job))
