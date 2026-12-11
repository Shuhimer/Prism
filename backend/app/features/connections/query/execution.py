"""Bounded result batches; schema reconciliation handles null-first batches."""
import os
import time
from contextlib import contextmanager, ExitStack
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import pyarrow as pa
import pyarrow.parquet as pq
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlglot import exp, Dialect
from .spec import QuerySpec, resolve
from .validation import validate


def authorize(spec):
    from .... import connectors
    entry=connectors.config().get(spec.connection)
    if not entry or entry['kind'] not in connectors.SQL_KINDS|{'postgres','jdbc'}: raise HTTPException(422,'Choose a registered SQL connection.')
    if spec.expected_connection_revision is not None and entry.get('_revision',0)!=spec.expected_connection_revision:
        raise HTTPException(409,'Connection changed. Reload the connection and test SQL again.',headers={'X-Prism-Error-Code':'connection_revision_changed'})
    connectors.source(spec.connection,entry['kind'])
    tree,dialect=validate(spec,entry)
    return entry,tree,dialect


def render(tree,dialect,jdbc=False):
    base=Dialect.get_or_raise(dialect).generator_class
    names=[]
    def placeholder(generator,node):
        names.append(node.name)
        return '?' if jdbc else ':'+node.name
    class Generator(base):
        TRANSFORMS={**base.TRANSFORMS,exp.Placeholder:placeholder}
    tree=tree.copy()
    if not jdbc:
        for literal in tree.find_all(exp.Literal):
            if literal.is_string: literal.set('this',literal.this.replace(':','\\:'))
    return Generator().generate(tree),names


@contextmanager
def rows(spec,entry,tree,dialect,values,preview):
    if entry['kind']=='jdbc':
        from .jdbc import rows as jdbc_rows
        with jdbc_rows(spec,entry,tree,dialect,values,preview) as result: yield result
        return
    from sqlalchemy import create_engine,text
    from sqlalchemy.engine import make_url
    from sqlalchemy.pool import NullPool
    from ..repository import credential
    from ..drivers import connection_args
    with ExitStack() as resources:
        if entry['kind'] in {'sqlite','duckdb'}:
            from ..files import source_url
            url=resources.enter_context(source_url(entry))
        else:
            url=credential(entry,'dsn')
            if entry['kind']=='postgres': url=make_url(url).set(drivername='postgresql+psycopg')
        args=connection_args(entry['kind'],spec.timeout_seconds)
        if entry['kind']=='postgres': args={'connect_timeout':spec.timeout_seconds}
        engine=create_engine(url,poolclass=NullPool,connect_args=args)
        resources.callback(engine.dispose)
        conn=resources.enter_context(engine.connect())
        from ..drivers import execution_deadline
        execution_deadline(conn,entry['kind'],spec.timeout_seconds,resources)
        query,_=render(tree,dialect)
        result=conn.execution_options(stream_results=True,yield_per=4096).execute(text(query),values)
        resources.callback(result.close)
        names=list(result.keys())
        from .schema import result_types
        declared=result_types(conn,result,kind=entry['kind'],tree=tree)
        yield names,lambda n:[tuple(row) for row in result.fetchmany(n)],declared



def write_parquet(names, fetch, declared, root, *, allow_empty=False):
    """Stream one SQL result to a bounded temporary Parquet, shared by refresh modes."""
    with TemporaryDirectory(dir=root.parent) as staging:
        schemas=[];parts=[];count=0;size=0
        limit=int(os.environ.get('PRISM_CONNECTOR_MAX_ROWS','100000000'))
        byte_limit=int(os.environ.get('PRISM_CONNECTOR_MAX_BYTES',str(5*1024**3)))
        batch_size=max(1,min(8192,100000//len(names)))
        while batch:=fetch(batch_size):
            count+=len(batch)
            if count>limit: raise HTTPException(413,'SQL result row limit exceeded.')
            from .schema import array
            table=pa.Table.from_arrays([array(column,declared.get(name)) for name,column in zip(names,zip(*batch))],names=names)
            if any(pa.types.is_nested(f.type) or pa.types.is_binary(f.type) for f in table.schema): raise HTTPException(422,'SQL results must contain scalar columns.')
            part=Path(staging)/f'{len(parts)}.parquet';pq.write_table(table,part,compression='zstd')
            size+=part.stat().st_size
            if size>byte_limit: raise HTTPException(413,'SQL result size limit exceeded.')
            parts.append(part);schemas.append(table.schema)
        if not count:
            if allow_empty:return 0
            raise HTTPException(422,'SQL returned no rows. Adjust filters or parameter values.')
        schema=pa.unify_schemas(schemas,promote_options='permissive')
        from ....storage import atomic_path
        with atomic_path(root) as partial:
            with pq.ParquetWriter(partial,schema,compression='zstd') as writer:
                for part in parts:
                    writer.write_table(pq.read_table(part).cast(schema));part.unlink()
                    if partial.stat().st_size>byte_limit: raise HTTPException(413,'SQL result size limit exceeded.')
    return count

def run(payload,preview=False):
    from .... import connectors, imports
    spec=QuerySpec.model_validate(payload)
    entry,tree,dialect=authorize(spec)
    values,executed_at=resolve(spec)
    try:
        with rows(spec,entry,tree,dialect,values,preview) as (names,fetch,declared):
            if not names or len(names)!=len(set(names)): raise HTTPException(422,'Give every result column a unique name using AS.')
            if preview:
                batch=fetch(101)
                if spec.expected_connection_revision is not None:authorize(spec)
                from ...tables.wire import rows as table_rows
                return jsonable_encoder({'connection_revision':entry.get('_revision',0),'columns':names,'rows':table_rows([dict(zip(names,row)) for row in batch[:100]]),'truncated':len(batch)>100,'schema':[{'name':name,'dtype':str(declared[name]) if declared.get(name) is not None else None} for name in names],'parameters':values,'executed_at':executed_at,'timezone':spec.timezone})
            root=connectors.temporary('.parquet')
            try:
                write_parquet(names,fetch,declared,root)
                if spec.expected_connection_revision is not None:authorize(spec)
                result=imports.ingest(spec.name,root,True)
                result['sql_execution']=jsonable_encoder({'parameters':values,'executed_at':executed_at,'timezone':spec.timezone})
                return result
            finally: root.unlink(missing_ok=True)
    except HTTPException: raise
    except Exception as exc: raise HTTPException(422,'SQL execution failed. Check syntax, parameter types, read permission and timeout. Driver details are withheld to protect credentials.') from exc
