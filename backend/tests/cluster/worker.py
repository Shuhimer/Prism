"""Fault-injection wrapper used only by integration tests, never packaged in the image."""
import os,sys,time
from app.cluster import operations
original=operations.execute

def delayed(kind,payload):
    time.sleep(float(os.environ.get('PRISM_TEST_DELAY','0')))
    return original(kind,payload)
operations.execute=delayed
from app.cluster.queue import app
app.worker_main(['worker','--loglevel=WARNING','--concurrency=1','--queues='+os.environ.get('PRISM_TEST_QUEUES','prism.interactive,prism.batch'),'--hostname='+sys.argv[1]+'@%h','--without-gossip','--without-mingle'])
