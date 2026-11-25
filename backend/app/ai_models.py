"""Workspace/personal provider registry. Credentials leave storage only for execution.

Direct HTTP/HTTPS connections pin a freshly validated DNS address; HTTPS retains
TLS hostname verification. Trusted deployment proxies keep their normal routing;
proxy administrators must enforce the same destination policy at their resolver.

Operations: PRISM_AI_ENCRYPTION_KEY is a Fernet key shared by API and workers;
provision it through the deployment secret store and retain it across restarts.
Changing it without re-encrypting rows prevents credential decryption. No key is
created on disk. PRISM_AI_ADMIN_SUBJECTS is a JSON list of authenticated subjects;
local mode is administrative. PRISM_AI_ALLOWED_HOSTS is an administrator JSON
list (or comma-separated list) of exact hosts permitted to resolve privately.
PostgreSQL metadata is created by cluster.db migration ai-models-v1; local mode
uses the existing SQLite catalog. The supported vision result records a bounded
two-region image analysis check, not a claim about general vision accuracy.
"""
import ipaddress
import json
import os
import socket
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from threading import BoundedSemaphore
from datetime import datetime, timezone
from uuid import uuid4
from urllib3.util import Timeout
from urllib.parse import urlsplit

import requests
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal
from . import storage, ai_policy
from .cluster.context import enabled, identity

router = APIRouter(prefix='/api/ai-models', tags=['ai-models'])
router.include_router(ai_policy.router)
_dns_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix='provider-dns')
_dns_slots = BoundedSemaphore(4)
TABLE = '''CREATE TABLE IF NOT EXISTS prism_ai_models (
 id TEXT PRIMARY KEY, workspace TEXT NOT NULL, owner_subject TEXT NOT NULL,
 scope TEXT NOT NULL, settings TEXT NOT NULL, credential TEXT NOT NULL,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL)'''


def migrate(conn):
    conn.execute(TABLE)
    conn.execute('CREATE INDEX IF NOT EXISTS prism_ai_models_workspace ON prism_ai_models(workspace,owner_subject)')


class ModelSettings(BaseModel):
    model_config = ConfigDict(extra='forbid')
    @model_validator(mode='before')
    @classmethod
    def ignore_legacy_output_settings(cls, value):
        if isinstance(value, dict):
            return {k:v for k,v in value.items() if k not in {'max_output_tokens','token_parameter'}}
        return value

    name: str = Field(min_length=1, max_length=120)
    scope: Literal['workspace', 'personal'] = 'personal'
    base_url: str = Field(min_length=1, max_length=2048)
    model: str = Field(min_length=1, max_length=200)
    api_key: str | None = Field(default=None, max_length=8192, repr=False)
    timeout_seconds: int = Field(default=60, ge=1, le=3600)
    tags: list[Literal['general', 'analysis', 'fast']] = Field(default_factory=lambda: ['general'], max_length=3)
    priority: int = Field(default=0, ge=-1000, le=1000)
    text_only: bool = False
    reasoning_effort: Literal['none', 'minimal', 'low', 'medium', 'high', 'xhigh'] | None = None
    context_window: int = Field(default=1048576, ge=8192, le=2097152)



def is_admin(workspace_admin=None):
    if not enabled():
        return True
    from . import accounts
    if (accounts.is_admin() if workspace_admin is None else workspace_admin):return True
    try:
        subjects = json.loads(os.environ.get('PRISM_AI_ADMIN_SUBJECTS', '[]'))
        return isinstance(subjects, list) and identity().subject in subjects
    except (ValueError, TypeError):
        return False


def _fernet():
    try:
        return Fernet(os.environ['PRISM_AI_ENCRYPTION_KEY'].encode())
    except (KeyError, ValueError):
        raise _destination_error('ai_encryption_unavailable', 'To save an API token, an administrator must configure a valid PRISM_AI_ENCRYPTION_KEY on API and worker services. Model discovery can succeed without this key.', 503) from None


def _encrypt(secret):
    return _fernet().encrypt(secret.encode()).decode() if secret else ''


def _decrypt(ciphertext):
    if not ciphertext:
        return ''
    try:
        return _fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken:
        raise _destination_error('ai_encryption_mismatch', 'The server encryption key cannot decrypt the saved API token. Restore the original PRISM_AI_ENCRYPTION_KEY or enter the token again after configuring the correct key on API and workers.', 503) from None


def _rows():
    who = identity()
    args = (who.workspace, who.subject)
    where = " WHERE workspace={p} AND (scope='workspace' OR owner_subject={p})"
    if enabled():
        from .cluster.db import connection
        with connection() as conn:
            return list(conn.execute('SELECT * FROM prism_ai_models' + where.format(p='%s'), args).fetchall())
    with storage.connect() as conn:
        conn.execute(TABLE)
        cursor = conn.execute('SELECT * FROM prism_ai_models' + where.format(p='?'), args)
        return [dict(zip([c[0] for c in cursor.description], row)) for row in cursor.fetchall()]


def _row(identifier):
    row = next((row for row in _rows() if row['id'] == identifier), None)
    if row is None:
        raise HTTPException(404, 'AI 모델 설정을 찾을 수 없습니다.')
    return row


def _public(row, can_manage_workspace=None):
    settings = json.loads(row['settings'])
    if settings.get('context_window') == 1000000:
        settings['context_window'] = 1048576
    settings.pop('max_output_tokens', None)
    settings.pop('token_parameter', None)
    return dict({'context_window':1048576,**settings}, id=row['id'], scope=row['scope'],
                has_api_key=bool(row['credential']), created_at=row['created_at'], updated_at=row['updated_at'],
                can_edit=(row['scope'] == 'personal' or (is_admin() if can_manage_workspace is None else can_manage_workspace)))


def _write(row):
    columns = ['id', 'workspace', 'owner_subject', 'scope', 'settings', 'credential', 'created_at', 'updated_at']
    values = tuple(row[c] for c in columns)
    sql = 'INSERT INTO prism_ai_models (' + ','.join(columns) + ') VALUES ({marks}) ON CONFLICT(id) DO UPDATE SET settings=excluded.settings,credential=excluded.credential,scope=excluded.scope,updated_at=excluded.updated_at'
    if enabled():
        from .cluster.db import connection
        with connection() as conn:
            conn.execute(sql.format(marks=','.join(['%s'] * len(columns))), values)
    else:
        with storage.connect() as conn:
            conn.execute(TABLE)
            conn.execute(sql.format(marks=','.join(['?'] * len(columns))), values)


def _allowed_hosts():
    # Deployment systems may serialize a scalar again (e.g. Helm toJson).
    # Accept host/CSV, JSON arrays and quoted strings without requiring shell syntax.
    value = os.environ.get('PRISM_AI_ALLOWED_HOSTS', '').strip()
    for _ in range(4):
        if not isinstance(value, str):
            break
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] == "'":
            value = value[1:-1]
            continue
        try:
            decoded = json.loads(value)
        except ValueError:
            break
        if decoded == value:
            break
        value = decoded
    values = value if isinstance(value, list) else value.split(',') if isinstance(value, str) else []
    return {host.strip().lower() for host in values if isinstance(host, str) and host.strip()}


def _destination_error(code, message, status=422):
    return HTTPException(status, message, headers={'X-Prism-Error-Code': code})


def validate_url(url):
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in {'http', 'https'} or not parsed.hostname or parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment:
            raise ValueError()
        host = parsed.hostname.lower()
        port = parsed.port or (443 if parsed.scheme == 'https' else 80)
        if parsed.port == 0 or any(c.isspace() for c in host):
            raise ValueError()
    except (ValueError, TypeError):
        raise _destination_error('ai_url_invalid', 'Use an HTTP/HTTPS API base URL without credentials, query parameters or fragments.') from None
    if not _dns_slots.acquire(timeout=0.1):
        raise _destination_error('ai_dns_busy', 'AI address lookup is busy. Retry shortly.', 503)
    try:
        pending = _dns_pool.submit(socket.getaddrinfo, host, port, type=socket.SOCK_STREAM)
    except Exception:
        _dns_slots.release()
        raise
    pending.add_done_callback(lambda _: _dns_slots.release())
    try:
        addresses = list({item[4][0] for item in pending.result(timeout=3)})
        if not addresses:
            raise OSError()
    except FutureTimeout:
        raise _destination_error('ai_dns_timeout', 'AI hostname lookup timed out. Check DNS from the API server.', 504) from None
    except OSError:
        raise _destination_error('ai_dns_failed', 'The API server cannot resolve the AI hostname. Check the hostname and server DNS.') from None
    if host not in _allowed_hosts() and any(not ipaddress.ip_address(address).is_global for address in addresses):
        raise _destination_error('ai_host_blocked', 'This AI address resolves to a private or reserved network. Ask the administrator to add the exact hostname or IP (without scheme, port or path) to PRISM_AI_ALLOWED_HOSTS on API and worker services.')
    return host, port, addresses


class _PinnedHTTPSConnection(__import__('urllib3').connection.HTTPSConnection):
    def _new_conn(self):
        from urllib3.util.connection import create_connection
        host, port, addresses = validate_url('https://' + ('[' + self.host + ']' if ':' in self.host else self.host) + ':' + str(self.port))
        return create_connection((addresses[0], port), self.timeout, source_address=self.source_address, socket_options=self.socket_options)


class _PinnedHTTPConnection(__import__('urllib3').connection.HTTPConnection):
    def _new_conn(self):
        from urllib3.util.connection import create_connection
        host,port,addresses=validate_url('http://' + ('['+self.host+']' if ':' in self.host else self.host) + ':'+str(self.port))
        return create_connection((addresses[0],port),self.timeout,source_address=self.source_address,socket_options=self.socket_options)

class _PinnedHTTPPool(__import__('urllib3').connectionpool.HTTPConnectionPool):
    ConnectionCls=_PinnedHTTPConnection


class _PinnedHTTPSPool(__import__('urllib3').connectionpool.HTTPSConnectionPool):
    ConnectionCls = _PinnedHTTPSConnection


class _SafeAdapter(requests.adapters.HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, **kwargs)
        self.poolmanager.pool_classes_by_scheme = dict(self.poolmanager.pool_classes_by_scheme, https=_PinnedHTTPSPool, http=_PinnedHTTPPool)


def provider_post(config, payload, deadline=None, *, models=False):
    """Bounded provider call: idle timeout for completions, total timeout for model lists."""
    ai_policy.enforce(config)
    if config.get('id'):
        current=_public(_row(config['id']))
        if current['base_url']!=config['base_url'] or current['model']!=config['model'] or current['scope']!=config.get('scope') or current['updated_at']!=config.get('updated_at'):
            raise HTTPException(409,'AI model settings changed. Select the model again before continuing.')
        ai_policy.enforce(current)
    streaming = not models and payload.get('stream') is True
    deadline = (time.monotonic() + config['timeout_seconds']) if streaming else (deadline or time.monotonic() + config['timeout_seconds'])
    url = config['base_url'].rstrip('/') + ('/models' if models else '/chat/completions')
    validate_url(url)
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError('Provider deadline expired')
    with requests.Session() as session:
        session.mount('https://', _SafeAdapter(max_retries=0))
        session.mount('http://', _SafeAdapter(max_retries=0))
        request=session.get if models else session.post
        kwargs={} if models else {'json':payload}
        headers={'Authorization':'Bearer '+config['api_key']} if config.get('api_key') else {}
        with request(url, **kwargs, headers=headers, timeout=Timeout(total=None if streaming else remaining, connect=min(5, remaining), read=remaining), allow_redirects=False, stream=True) as response:
            if 300 <= response.status_code < 400:
                raise HTTPException(422, 'AI API의 다른 주소로 이동하는 응답은 허용하지 않습니다.')
            if not models and response.status_code < 400:
                from .features.ai_stream import read_completion
                if config.get('_bounded_prompt'):
                    return read_completion(response, config['timeout_seconds'], hard_deadline=deadline)
                return read_completion(response, config['timeout_seconds'])
            body = bytearray()
            response.raw.decode_content = True
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError('Provider deadline expired')
                # read1 performs at most one socket read; refresh its timeout so
                # slow streaming cannot extend the total request deadline.
                try:
                    response.raw._fp.fp.raw._sock.settimeout(remaining)
                except AttributeError:
                    raise ValueError('Provider transport cannot enforce a total deadline') from None
                chunk = response.raw.read1(4096)
                if not chunk:
                    break
                body.extend(chunk)
                if len(body) > 512_000:
                    raise ValueError('Provider response exceeds limit')
                if response.raw.length_remaining == 0 or response.raw.closed:
                    break
            if response.status_code >= 400:
                # Do not propagate provider bodies; they may echo credentials.
                raise ProviderFailure(response.status_code, bytes(body).lower())
            return json.loads(body)


class ProviderFailure(Exception):
    def __init__(self, status, body):
        super().__init__('Provider rejected request')
        self.status = status
        self.stream_rejected = status in (400,422) and any(term in body for term in (b'stream is not supported',b'streaming is not supported',b'does not support streaming',b"'stream' is not supported",b'unsupported parameter: stream',b"unsupported parameter 'stream'"))
        self.vision_rejected = status in (400, 404, 415, 422) and any(term in body for term in (b'not support image', b'unsupported image', b'does not support image', b'image_url is not supported', b'only text', b'vision is not supported'))


def _vision_challenge():
    """Two random color regions: answer cannot be inferred from the prompt."""
    import base64
    import secrets
    import struct
    import zlib
    colors = {'red': (255, 0, 0), 'blue': (0, 0, 255), 'green': (0, 180, 0),
              'yellow': (255, 255, 0), 'black': (0, 0, 0), 'white': (255, 255, 255)}
    left, right = secrets.SystemRandom().sample(list(colors), 2)
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    row = b'\x00' + bytes(colors[left]) * 64 + bytes(colors[right]) * 64
    png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 128, 64, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(row * 64)) + chunk(b'IEND', b''))
    return base64.b64encode(png).decode(), {'left': left, 'right': right}


def _vision_answer(content):
    import re
    if isinstance(content, list):
        content = ''.join(part.get('text', '') for part in content if isinstance(part, dict) and part.get('type') in ('text', 'output_text'))
    if not isinstance(content, str):
        return None
    match = re.search(r'\{[^{}]*\}', content)
    if not match:
        return None
    try:
        value = json.loads(match.group())
        return {key: str(value[key]).strip().lower() for key in ('left', 'right')}
    except (ValueError, KeyError, TypeError):
        return None


def probe(config):
    status, evidence = 'unknown', 'Provider vision capability could not be verified.'
    try:
        image, expected = _vision_challenge()
        result = provider_post(config, {'model': config['model'], 'messages': [{'role': 'user', 'content': [
            {'type': 'text', 'text': 'Analyze the attached image. Identify the color of its left half and right half. Reply with a JSON object with keys left and right. Use English color names: red, blue, green, yellow, black, white.'},
            {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + image}}]}]},
            deadline=time.monotonic() + min(55, config['timeout_seconds']))
        answer = result['choices'][0]['message']['content']
        if _vision_answer(answer) == expected:
            status, evidence = 'supported', 'The attached test image was analyzed and both region colors were identified correctly. This does not prove general vision quality.'
        else:
            evidence = ('Image probe exhausted its output budget; support remains unverified.' if result['choices'][0].get('finish_reason') == 'length' else 'Image analysis did not identify both region colors; support remains unverified.')
    except ProviderFailure as exc:
        if exc.vision_rejected:
            status, evidence = 'unsupported', 'Provider explicitly rejected image input.'
        else:
            evidence = 'Provider rejected the probe; vision support remains unverified.'
    except Exception:
        # Deliberately fixed evidence: exception messages can contain provider keys.
        pass
    return {'vision_status': status, 'vision_evidence': evidence, 'vision_checked_at': datetime.now(timezone.utc).isoformat()}


def _editable(row):
    if row['scope'] == 'workspace' and not is_admin():
        raise HTTPException(403, '공용 AI 모델을 변경하려면 관리자 권한이 필요합니다.')


class DiscoverModels(BaseModel):
    model_id: str | None = Field(default=None,min_length=1,max_length=200)
    base_url: str = Field(min_length=1,max_length=2048)
    api_key: str | None = Field(default=None,max_length=8192,repr=False)
    timeout_seconds: int = Field(default=60,ge=1,le=3600)
    scope: Literal['workspace','personal'] = 'personal'


@router.post('/discover')
def discover_models(request: DiscoverModels):
    if request.scope=='workspace' and not is_admin():raise HTTPException(403,'Workspace model management requires administrator permission.')
    data=request.model_dump(exclude={'model_id'})
    if request.model_id:
        row=_row(request.model_id)
        _editable(row)
        saved=json.loads(row['settings'])
        # A saved secret is reusable only at its original API root. A changed
        # host/path must receive a newly entered token, never the stored secret.
        if request.api_key is None and request.base_url.strip().rstrip('/')==saved['base_url'].strip().rstrip('/'):
            data['api_key']=_decrypt(row['credential'])
    ai_policy.enforce(data)
    validate_url(request.base_url)
    try:
        result=provider_post(data,None,models=True)
        values=result.get('data',[])
        if not isinstance(values,list): raise ValueError()
        names=sorted({row['id'] for row in values if isinstance(row,dict) and isinstance(row.get('id'),str) and 0<len(row['id'])<=200})[:1000]
        return {'models':names}
    except HTTPException:
        raise
    except ProviderFailure as error:
        if error.status in (401,403):
            raise _destination_error('ai_auth_failed', 'The AI provider rejected authentication. Check the token and model access permissions.') from None
        if error.status == 404:
            raise _destination_error('ai_models_missing', 'The model list endpoint was not found. Check the API base path (often /v1), or enter a model ID manually.') from None
        raise _destination_error('ai_provider_failed', 'The AI provider rejected model discovery. Check provider availability or enter a model ID manually.') from None
    except (requests.Timeout, TimeoutError):
        raise _destination_error('ai_connect_timeout', 'The AI provider connection timed out. Check the server network and timeout setting.') from None
    except requests.ConnectionError:
        raise _destination_error('ai_connect_failed', 'The API server could not connect to the AI provider. Check the host, port, TLS certificate and server network.') from None
    except Exception:
        raise HTTPException(422,'Model list could not be loaded. Check the URI/token or enter the model ID manually.') from None


@router.get('')
def list_models():
    try:
        _fernet()
        credential_storage_ready = True
    except HTTPException:
        credential_storage_ready = False
    from . import accounts
    workspace_admin = accounts.is_admin()
    can_manage_models = is_admin(workspace_admin)
    return {'credential_storage_ready': credential_storage_ready, 'models': [_public(row, can_manage_models) for row in _rows()],
            'can_manage_workspace_models': can_manage_models, 'can_edit_workspace_policy': workspace_admin,
            # Legacy flags describe shared model management, including AI delegates.
            'is_admin': can_manage_models, 'can_manage_workspace': can_manage_models}


def _save(settings, old=None):
    if old:
        _editable(old)
    if settings.scope == 'workspace' and not is_admin():
        raise HTTPException(403, '공용 AI 모델을 변경하려면 관리자 권한이 필요합니다.')
    if old and old.get('credential') and settings.api_key is None and settings.base_url.strip().rstrip('/')!=json.loads(old['settings'])['base_url'].strip().rstrip('/'):
        raise _destination_error('ai_token_reentry_required','Changing an AI API address requires entering the API token again, or creating a model without a token.')
    ai_policy.enforce(settings.model_dump())
    validate_url(settings.base_url)
    data = settings.model_dump(exclude={'api_key', 'scope'})
    credential = old['credential'] if old and settings.api_key is None else _encrypt(settings.api_key or '')
    # Probe only with ephemeral plaintext. No plaintext appears in stored settings.
    config = dict(data, scope=settings.scope, api_key=_decrypt(credential))
    data.update(probe(config))
    now = datetime.now(timezone.utc).isoformat()
    row = {'id': old['id'] if old else str(uuid4()), 'workspace': identity().workspace,
           'owner_subject': old['owner_subject'] if old else identity().subject, 'scope': settings.scope,
           'settings': json.dumps(data), 'credential': credential,
           'created_at': old['created_at'] if old else now, 'updated_at': now}
    _write(row)
    return _public(row)


@router.post('', status_code=201)
def create_model(settings: ModelSettings):
    return _save(settings)


@router.put('/{identifier}')
def update_model(identifier: str, settings: ModelSettings):
    return _save(settings, _row(identifier))


@router.delete('/{identifier}')
def delete_model(identifier: str):
    row = _row(identifier)
    _editable(row)
    if enabled():
        from .cluster.db import connection
        with connection() as conn:
            conn.execute('DELETE FROM prism_ai_models WHERE id=%s AND workspace=%s', (identifier, identity().workspace))
    else:
        with storage.connect() as conn:
            conn.execute('DELETE FROM prism_ai_models WHERE id=? AND workspace=?', (identifier, identity().workspace))
    return {'deleted': True}


@router.post('/{identifier}/probe')
def reprobe_model(identifier: str):
    row = _row(identifier)
    _editable(row)
    data = json.loads(row['settings'])
    ai_policy.enforce(dict(data,scope=row['scope']))
    data.update(probe(dict(data,scope=row['scope'], api_key=_decrypt(row['credential']))))
    row = dict(row, settings=json.dumps(data), updated_at=datetime.now(timezone.utc).isoformat())
    _write(row)
    return _public(row)


def resolve_model(model_id=None, has_images=False, task='general', message='', allow_personal=True):
    rows = _rows()
    registry_available=bool(rows)
    if not allow_personal:
        rows = [row for row in rows if row['scope'] == 'workspace']
    if model_id:
        rows = [row for row in rows if row['id'] == model_id]
        if not rows:
            raise HTTPException(404, 'AI 모델 설정을 찾을 수 없습니다.')
    elif not rows:
        if registry_available:raise HTTPException(422,'공유 AI 설명에 사용할 공용 모델이 없습니다. 관리자가 워크스페이스 모델을 등록해야 합니다.')
        return None
    candidates = []
    tag = 'analysis' if task in ('analysis', 'insight') or any(word in message.lower() for word in ('analy', '통계', '분석', 'trend', 'correlation')) else 'fast' if task == 'metadata' or any(word in message.lower() for word in ('quick', 'fast', '간단', '빠르')) else 'general'
    for row in rows:
        public = _public(row)
        try:ai_policy.enforce(public)
        except HTTPException:
            if model_id:raise
            continue
        if has_images and (public.get('text_only') or public.get('vision_status') != 'supported'):
            continue
        candidates.append((row, public))
    if not candidates:
        raise HTTPException(422, '이미지 지원이 확인된 AI 모델이 없습니다.' if has_images else '사용 가능한 AI 모델 설정이 없습니다.')
    candidates.sort(key=lambda pair: (-int(tag in pair[1].get('tags', [])), -pair[1].get('priority', 0), -int(pair[0]['scope'] == 'personal'), pair[0]['id']))
    row, public = candidates[0]
    validate_url(public['base_url'])
    return {**public, 'api_key': _decrypt(row['credential']), 'rationale': ('Explicit model selection' if model_id else 'Automatic routing: ' + tag) + ('; verified image support' if has_images else '')}
