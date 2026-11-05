"""Real JDBC round trip with an administrator supplied H2 JAR."""
import argparse
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--jar',required=True,type=Path)
args=parser.parse_args()
jar=args.jar.resolve()
if not jar.is_file():parser.error('JAR not found')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
import jpype
from app import connectors,storage
os.environ['PRISM_JDBC_DRIVER_DIR']=str(jar.parent)
jdbc_url='jdbc:h2:mem:prism_connector_smoke;DB_CLOSE_DELAY=-1'
with TemporaryDirectory() as folder,storage.use_catalog(Path(folder)/'catalog.sqlite3'):
    from app.features.connections.repository import save
    from app.features.connections.schemas import ConnectionSpec
    save(ConnectionSpec(alias='test_h2',kind='jdbc',settings={'jar':jar.name,'driver_class':'org.h2.Driver','tables':['PUBLIC.FACTS']},secrets={'jdbc_url':jdbc_url,'username':'sa','password':'smoke-password'}))
    jpype.startJVM(classpath=[str(jar)],convertStrings=True)
    jpype.JClass('org.h2.Driver')
    conn=jpype.JClass('java.sql.DriverManager').getConnection(jdbc_url,'sa','smoke-password')
    statement=conn.createStatement()
    statement.execute('CREATE TABLE FACTS (ID BIGINT, AMOUNT DOUBLE, LABEL VARCHAR(30))')
    statement.execute("INSERT INTO FACTS VALUES (1, 3.5, 'a'), (2, 5.5, 'b')")
    conn.close()
    result=connectors.import_jdbc({'connection':'test_h2','table':'PUBLIC.FACTS','name':'H2 facts','timeout_seconds':60})
    assert result['rows']==2
    assert {column['name'] for column in result['columns']}=={'ID','AMOUNT','LABEL'}
    print('PASS: H2 JDBC -> 2-row Parquet dataset')
