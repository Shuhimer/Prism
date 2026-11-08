"""Shared polling for successful durable jobs in real cluster tests."""
import time


def wait(client,job):
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        item=client.get('/api/jobs/'+job['id']).json()
        if item['status'] in {'succeeded','failed','cancelled'}:
            assert item['status']=='succeeded',item
            return item
        time.sleep(.1)
    raise AssertionError('job timeout')
