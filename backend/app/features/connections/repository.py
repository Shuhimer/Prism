"""Durable workspace registry. No process-global credential mutation or public secret reads."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from ... import accounts, storage
from ...cluster.context import enabled,identity
from ...infrastructure.persistence.sqlite import ensure_schema
from .schemas import validate, FIELDS

SCHEMA='''CREATE TABLE IF NOT EXISTS prism_connections (
 workspace TEXT NOT NULL,alias TEXT NOT NULL,kind TEXT NOT NULL,settings TEXT NOT NULL,
 credential TEXT NOT NULL,enabled INTEGER NOT NULL,timeout_seconds INTEGER NOT NULL,
 revision INTEGER NOT NULL,updated_at TEXT NOT NULL,PRIMARY KEY(workspace,alias));'''
def migrate(conn):conn.execute(SCHEMA)
@contextmanager
def connection(write=False):
    if not enabled():
        with storage.connect() as conn:ensure_schema(conn,'data-connections-v1',SCHEMA)
    with accounts.connection(write=write,resource='connectors' if write else None) as conn:yield conn

def encryption_ready():
    if not enabled():return True
    try:Fernet((os.environ.get('PRISM_CONNECTOR_ENCRYPTION_KEY') or os.environ['PRISM_AI_ENCRYPTION_KEY']).encode());return True
    except (KeyError,ValueError):return False

def cipher(create=False):
    value=os.environ.get('PRISM_CONNECTOR_ENCRYPTION_KEY') or os.environ.get('PRISM_AI_ENCRYPTION_KEY')
    if not value and not enabled():
        path=storage.catalog_path().parent/'.connector-key'
        # Writes call this under the catalog's BEGIN IMMEDIATE lock. The key is
        # outside exported metadata and must be backed up with the local volume.
        if not path.exists():
            if not create:raise HTTPException(503,'Saved connection key is missing. Restore .connector-key from backup.')
            key=Fernet.generate_key()
            try:
                fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
                with os.fdopen(fd,'wb') as stream:stream.write(key);stream.flush();os.fsync(stream.fileno())
            except FileExistsError:pass
        value=path.read_text()
    try:return Fernet(value.encode())
    except (AttributeError,ValueError):raise HTTPException(503,'Configure PRISM_CONNECTOR_ENCRYPTION_KEY on API and workers before saving credentials.') from None

def decrypt(row):
    if not row['credential']:return {}
    try:return json.loads(cipher().decrypt(row['credential'].encode()))
    except (InvalidToken,ValueError):raise HTTPException(503,'Saved connection credentials cannot be decrypted. Restore the original encryption key.') from None

def rows():
    with connection() as conn:
        return [dict(r) for r in accounts.execute(conn,'SELECT * FROM prism_connections WHERE workspace=? ORDER BY alias',(identity().workspace,)).fetchall()]

def get(alias):
    with connection() as conn:row=accounts.execute(conn,'SELECT * FROM prism_connections WHERE workspace=? AND alias=?',(identity().workspace,alias)).fetchone()
    if not row:raise HTTPException(404,'Connection not found.')
    return dict(row)

def public(row):
    settings=json.loads(row['settings'])
    # Presence flags are stored with settings so listing never decrypts credentials.
    secret_fields=settings.pop('_credential_fields',[])
    settings.pop('_database_file',None)
    return dict(alias=row['alias'],kind=row['kind'],settings=settings,credential_fields=secret_fields,enabled=bool(row['enabled']),timeout_seconds=row['timeout_seconds'],revision=row['revision'],updated_at=row['updated_at'],origin='managed')

def save(spec, *, database_file=None):
    accounts.require_admin()
    with connection(write=True) as conn:
        accounts.require_admin_in(conn)
        row=accounts.execute(conn,'SELECT * FROM prism_connections WHERE workspace=? AND alias=?',(identity().workspace,spec.alias)).fetchone()
        if (row['revision'] if row else 0)!=spec.revision:raise HTTPException(409,'Connection changed. Reload before saving.')
        if row and row['kind']!=spec.kind:raise HTTPException(409,'Connection type cannot change; create a new connection.')
        secrets=decrypt(row) if row and not database_file else {}
        for key,value in spec.secrets.items():
            if value is None:secrets.pop(key,None)
            elif value:secrets[key]=value
        stored_file=json.loads(row['settings']).get('_database_file') if row else None
        if spec.kind in {'sqlite','duckdb'}:
            if database_file and stored_file:
                previous=json.loads(row['settings'])
                allowed=previous.get('tables',[])
                if not set(allowed).issubset(database_file['tables']):
                    raise HTTPException(422,'The replacement must contain all currently allowed tables. The existing file is unchanged.')
                # Do not silently grant access to newly uploaded tables.
                spec.settings['tables']=allowed
                from .files import retire_local
                retire_local(stored_file)
            database_file=database_file or stored_file
            if not database_file:raise HTTPException(422,'Upload the database file in Settings → Data connections.')
            if spec.settings.get('file_name')!=database_file['name']:raise HTTPException(422,'The uploaded filename cannot be changed.')
            tables=spec.settings.get('tables') or database_file['tables']
            if not isinstance(tables,list) or any(table not in database_file['tables'] for table in tables):raise HTTPException(422,'Choose regular tables present in the uploaded database.')
            spec.settings['tables']=tables
        validate(spec,secrets)
        credential=cipher(create=True).encrypt(json.dumps(secrets).encode()).decode() if secrets else ''
        settings=json.dumps({**spec.settings,'_credential_fields':sorted(secrets),**({'_database_file':database_file} if database_file else {})})
        args=(identity().workspace,spec.alias,spec.kind,settings,credential,int(spec.enabled),spec.timeout_seconds,spec.revision+1,accounts.now())
        accounts.execute(conn,'''INSERT INTO prism_connections VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(workspace,alias) DO UPDATE SET settings=excluded.settings,credential=excluded.credential,enabled=excluded.enabled,timeout_seconds=excluded.timeout_seconds,revision=excluded.revision,updated_at=excluded.updated_at''',args)
        accounts.audit(conn,spec.alias,'connection.save',{'kind':spec.kind,'enabled':spec.enabled})
    return public(get(spec.alias))

def remove(alias,revision):
    accounts.require_admin()
    from ... import managed_sources
    # Include disabled, inaccessible and retained registrations; a filtered user list
    # would incorrectly permit deleting a connection after it is disabled.
    with managed_sources.connection(readonly=True) as conn:
        refs=managed_sources.execute(conn,'SELECT state FROM prism_managed_sources WHERE workspace=?',(identity().workspace,)).fetchall()
    if any((r['state'] if isinstance(r['state'],dict) else json.loads(r['state'])).get('connection')==alias for r in refs):raise HTTPException(409,'Online datasets use this connection. Remove those source registrations before deleting the connection, or disable it.')
    removed_file=json.loads(get(alias)['settings']).get('_database_file')
    with connection(write=True) as conn:
        accounts.require_admin_in(conn)
        cursor=accounts.execute(conn,'DELETE FROM prism_connections WHERE workspace=? AND alias=? AND revision=?',(identity().workspace,alias,revision))
        if not cursor.rowcount:raise HTTPException(409,'Connection changed or was removed. Reload before deleting.')
        accounts.audit(conn,alias,'connection.delete',{})
    from .files import remove_local
    remove_local(removed_file)
    return {'deleted':True}

def runtime_entries():
    result={}
    for row in rows():
        if not row['enabled']:continue
        settings=public(row)['settings']
        descriptor=json.loads(row['settings']).get('_database_file')
        group=settings.get('resource_id') or row['alias']
        result[row['alias']]={**settings,'kind':row['kind'],'timeout_seconds':row['timeout_seconds'],'workspaces':[identity().workspace],'resource_id':'connection:'+identity().workspace+':'+group,'_registry_alias':row['alias'],'_revision':row['revision'],**({'_database_file':descriptor} if descriptor else {})}
    return result


def credential(entry,field,required=True):
    if entry.get('_registry_alias'):
        row=get(entry['_registry_alias'])
        if not row['enabled']:raise HTTPException(409,'This connection is disabled.')
        value=decrypt(row).get(field,'')
    else:
        raise HTTPException(422,'Choose a connection registered in Settings → Data connections.')
    if required and not value:raise HTTPException(503,'Connection credentials are not configured.')
    return value

def aws_credentials(entry):
    if not entry.get('_registry_alias'):
        require_deployment_identity(entry)
        return {}
    row=get(entry['_registry_alias'])
    if not row['enabled']:raise HTTPException(409,'This connection is disabled.')
    values=decrypt(row)
    if not values.get('access_key_id') or not values.get('secret_access_key'): require_deployment_identity(entry)
    return {key:values[field] for key,field in [('aws_access_key_id','access_key_id'),('aws_secret_access_key','secret_access_key'),('aws_session_token','session_token')] if values.get(field)}


def require_deployment_identity(entry):
    """Only deployment-approved workspace resources may use shared cloud identity.

    Policy values are exact public connection settings, not user-editable grants.
    A changed resource or endpoint requires a new deployment approval.
    """
    if not enabled(): return
    try:
        policy=json.loads(os.environ.get('PRISM_CONNECTOR_IDENTITY_POLICY','{}'))
        approval=policy[identity().workspace][entry['_registry_alias']]
        row=get(entry['_registry_alias'])
        expected={'kind':row['kind'],'settings':public(row)['settings']}
        keys={field['key'] for field in FIELDS[row['kind']] if field['type']!='secret' and field['key']!='resource_id'}
        current=all(entry.get(key)==expected['settings'].get(key) for key in keys)
        if approval == expected and entry['kind']==row['kind'] and current: return
    except (ValueError,TypeError,KeyError): pass
    raise HTTPException(403,'Deployment identity is not approved for this workspace connection. Ask the deployment administrator to configure PRISM_CONNECTOR_IDENTITY_POLICY or supply connection credentials.')


def require_cloud_access(entry):
    if entry['kind'] in {'gcs','bigquery','athena','delta','iceberg'}:
        require_deployment_identity(entry)
