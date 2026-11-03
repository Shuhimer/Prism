from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from app.cluster import db

def test_locale_defaults_shared_by_pods_and_revision_fenced(cluster):
    workspace='locale-'+uuid4().hex
    first=cluster['client'](workspace)
    second=cluster['client'](workspace,18081)
    try:
        assert first.get('/api/me').status_code==200
        assert first.patch('/api/admin/language',json={'language':'de','revision':1}).status_code==403
        with db.connection() as conn:
            conn.execute("UPDATE prism_accounts SET role='admin' WHERE workspace=%s AND subject='user'",(workspace,))
        initial=first.get('/api/admin/language').json()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(client.patch,'/api/admin/language',json={'language':lang,'timezone':zone,'revision':initial['revision']}) for client,lang,zone in [(first,'de','Europe/Berlin'),(second,'ja','Asia/Tokyo')]]
            assert sorted(f.result().status_code for f in futures)==[200,409]
        a=first.get('/api/language').json();b=second.get('/api/language').json()
        assert a==b and a['revision']==initial['revision']+1
        other=cluster['client']('other-'+uuid4().hex)
        try:assert other.get('/api/language').json()['timezone']=='system'
        finally:other.close()
    finally:first.close();second.close()
