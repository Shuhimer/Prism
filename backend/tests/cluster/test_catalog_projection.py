"""A real PostgreSQL catalog read must not transfer full stored profiles."""
import json
from contextlib import contextmanager
from psycopg.types.json import Jsonb
from app.cluster import db, repository
from app.cluster.context import scope
from ..support.cluster_database import database


def test_catalog_projection_bounds_profile_transfer(database, monkeypatch):
    with scope('alice', 'team'), db.connection() as conn:
        conn.execute("INSERT INTO prism_jobs(id,workspace,actor,kind,payload,request_hash,status) VALUES ('catalog-origin','team','alice','demo','{}','catalog','succeeded')")
        profile={'rows':100000000,'columns':[{'name':f'column_{i}'} for i in range(300)],'preview':[{'large':'x'*1000000}]}
        for workspace,identifier,published in [('team','visible',True),('team','pending',False),('other','private',True)]:
            conn.execute("INSERT INTO prism_datasets(workspace,id,name,definition,profile,published,actor,origin_job,fence) VALUES (%s,%s,'wide',%s,%s,%s,'alice','catalog-origin',1)",
                         (workspace,identifier,Jsonb({'kind':'file','path':'private.parquet'}),Jsonb(profile),published))
    original=db.connection
    transferred=[]
    @contextmanager
    def tracked_connection():
        with original() as conn:
            class Connection:
                def execute(self,*args,**kwargs):
                    cursor=conn.execute(*args,**kwargs)
                    class Cursor:
                        def fetchall(self):
                            rows=cursor.fetchall()
                            transferred.append(len(json.dumps(rows,default=str)))
                            return rows
                    return Cursor()
            yield Connection()
    monkeypatch.setattr(db,'connection',tracked_connection)
    with scope('alice','team'):
        for include_definition in [False,True]:
            result=repository.datasets(include_catalog_definition=include_definition)
            assert len(result)==1 and result[0]['id']=='visible'
            assert result[0]['rows']==100000000 and result[0]['column_count']==300
            assert ('_catalog_definition' in result[0])==include_definition
            assert 'profile' not in result[0]
    assert max(transferred)<1000, transferred
