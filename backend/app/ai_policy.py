"""Workspace AI egress policy, separate from DNS/SSRF destination validation."""
import ipaddress
import json
from urllib.parse import urlsplit
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from . import accounts
from .cluster.context import enabled, identity
from .infrastructure.persistence.sqlite import ensure_schema

router=APIRouter(prefix='/policy',tags=['ai-models'])
SCHEMA='''CREATE TABLE IF NOT EXISTS prism_ai_policy (
 workspace TEXT PRIMARY KEY, settings TEXT NOT NULL, revision INTEGER NOT NULL)'''


def migrate(conn):
    conn.execute(SCHEMA)


def origin(value):
    """Normalize an exact HTTP origin; no wildcard, credentials or URL path."""
    try:
        url=urlsplit(value)
        host=url.hostname
        if url.scheme not in {'http','https'} or not host or url.username is not None or url.password is not None or url.query or url.fragment:
            raise ValueError()
        if any(c.isspace() for c in host) or '*' in host or url.port==0:
            raise ValueError()
        try:
            address=ipaddress.ip_address(host)
            host='['+address.compressed+']' if address.version==6 else address.compressed
        except ValueError:
            host=host.encode('idna').decode().lower()
        port=url.port or (443 if url.scheme=='https' else 80)
        return f'{url.scheme}://{host}'+('' if port==(443 if url.scheme=='https' else 80) else f':{port}')
    except (TypeError,ValueError,UnicodeError):
        raise ValueError('Use an exact HTTP/HTTPS origin without credentials, wildcards, query or fragment') from None


class Policy(BaseModel):
    model_config=ConfigDict(extra='forbid')
    allow_personal_models:bool=True
    restrict_destinations:bool=False
    approved_origins:list[str]=Field(default_factory=list,max_length=100)
    run_retention_days:int=Field(default=30,ge=1,le=3650)
    run_max_calls:int|None=Field(default=None,ge=1,le=1000)
    run_max_tokens:int|None=Field(default=None,ge=10000,le=100000000)
    revision:int=Field(default=0,ge=0)

    @field_validator('approved_origins')
    @classmethod
    def valid_origins(cls,values):
        normalized=[]
        for value in values:
            if len(value)>2048 or urlsplit(value).path not in ('','/'):
                raise ValueError('Approved destinations must be origins without API paths')
            normalized.append(origin(value))
        return list(dict.fromkeys(normalized))


def read(conn=None):
    if conn is None:
        with accounts.connection() as connection:return read(connection)
    if not enabled() and not conn.in_transaction:ensure_schema(conn,'ai-egress-policy-v1',SCHEMA)
    row=accounts.execute(conn,'SELECT settings,revision FROM prism_ai_policy WHERE workspace=?',(identity().workspace,)).fetchone()
    if not row:
        return Policy()
    settings = json.loads(row['settings'])
    if settings.pop('_budget_version', 1) == 1:
        # Older forms persisted both defaults even when only the origin policy changed.
        for key, previous_default in (('run_max_calls', 128), ('run_max_tokens', 8_000_000)):
            if settings.get(key) == previous_default:
                settings[key] = None
    return Policy(**settings, revision=row['revision'])


@router.get('')
def get_policy():
    return {**read().model_dump(),'can_manage':accounts.is_admin()}


@router.put('')
def put_policy(spec:Policy):
    accounts.require_admin()
    read() # Initialize local schema before opening the write transaction.
    with accounts.connection(write=True) as conn:
        accounts.require_admin_in(conn)
        current=read(conn)
        if spec.revision!=current.revision:raise HTTPException(409,'AI policy changed. Reload before saving.')
        settings=spec.model_dump(exclude={'revision'})
        accounts.execute(conn,'INSERT INTO prism_ai_policy (workspace,settings,revision) VALUES (?,?,?) ON CONFLICT(workspace) DO UPDATE SET settings=excluded.settings,revision=excluded.revision',
                         (identity().workspace,json.dumps({**settings,'_budget_version':2}),current.revision+1))
        accounts.audit(conn,identity().workspace,'ai.policy.update',settings)
        return {**settings,'revision':current.revision+1,'can_manage':True}


def enforce(config):
    """Recheck current policy immediately before every provider HTTP request."""
    policy=read()
    scope=config.get('scope')
    if scope=='personal' and not policy.allow_personal_models:
        raise HTTPException(403,'Personal AI models are disabled by workspace policy.',headers={'X-Prism-Error-Code':'ai_personal_blocked'})
    if policy.restrict_destinations and origin(config['base_url']) not in policy.approved_origins:
        raise HTTPException(403,'This AI destination is not approved by workspace policy.',headers={'X-Prism-Error-Code':'ai_destination_blocked'})
