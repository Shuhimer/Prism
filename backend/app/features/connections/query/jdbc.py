"""JDBC prepared statements share query validation and parameter recipes."""
import os,re
from contextlib import contextmanager
from datetime import date,datetime
from pathlib import Path
from fastapi import HTTPException
from ..repository import credential

@contextmanager
def rows(spec,entry,tree,dialect,values,preview):
    import jpype
    from ....connectors import jdbc_schema,jdbc_row
    from .execution import render
    root=Path(os.environ.get('PRISM_JDBC_DRIVER_DIR','/app/jdbc-drivers')).resolve()
    jar=(root/entry.get('jar','')).resolve()
    if not jar.is_relative_to(root) or not jar.is_file() or jar.suffix.lower()!='.jar': raise HTTPException(503,'Registered JDBC driver is unavailable.')
    driver=entry.get('driver_class','')
    if not re.fullmatch(r'[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)+',driver): raise HTTPException(503,'Invalid JDBC driver class.')
    if not jpype.isJVMStarted(): jpype.startJVM(classpath=[str(jar)],convertStrings=True)
    else: jpype.addClassPath(str(jar))
    connection=statement=result=None
    try:
        jpype.JClass(driver);manager=jpype.JClass('java.sql.DriverManager');manager.setLoginTimeout(spec.timeout_seconds)
        connection=manager.getConnection(credential(entry,'jdbc_url'),credential(entry,'username'),credential(entry,'password'));connection.setReadOnly(True)
        query,names=render(tree,dialect,True)
        statement=connection.prepareStatement(query);statement.setQueryTimeout(spec.timeout_seconds);statement.setFetchSize(4096)
        if preview: statement.setMaxRows(101)
        for i,name in enumerate(names,1):
            value=values[name]
            if isinstance(value,bool): statement.setBoolean(i,value)
            elif isinstance(value,int): statement.setLong(i,value)
            elif isinstance(value,float): statement.setDouble(i,value)
            elif isinstance(value,datetime): statement.setTimestamp(i,jpype.JClass('java.sql.Timestamp').valueOf(value.replace(tzinfo=None).isoformat(' ')))
            elif isinstance(value,date): statement.setDate(i,jpype.JClass('java.sql.Date').valueOf(value.isoformat()))
            else: statement.setString(i,value)
        result=statement.executeQuery();metadata=result.getMetaData();arrow,codes=jdbc_schema(metadata)
        def fetch(n):
            batch=[]
            for _ in range(n):
                if not result.next(): break
                row=jdbc_row(result,codes,metadata);batch.append(tuple(row[name] for name in arrow.names))
            return batch
        yield arrow.names,fetch,{field.name:field.type for field in arrow}
    finally:
        for item in (result,statement,connection):
            if item is not None:
                try:item.close()
                except Exception:pass
