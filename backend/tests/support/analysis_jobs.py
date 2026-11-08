"""Successful local analysis-job polling shared by executable acceptance tests."""
import time
import pytest


def complete(client, response):
    if isinstance(response, str):
        identifier = response
    else:
        assert response.status_code == 202, response.text
        identifier = response.json()['id']
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        job = client.get('/api/jobs/' + identifier).json()
        if job['status'] == 'succeeded':
            return job
        assert job['status'] not in {'failed', 'cancelled'}, job
        time.sleep(.05)
    pytest.fail('Analysis job did not finish')
