"""Verify signed identities; arbitrary client workspace headers are never trusted."""
import os
import asyncio
import time
from functools import lru_cache
from pathlib import Path
import jwt
from fastapi import HTTPException
from starlette.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.formparsers import MultiPartException
from .context import enabled,scope

PUBLIC={'/api/health','/api/ready','/api/capabilities'}


@lru_cache(maxsize=4)
def jwks(url): return jwt.PyJWKClient(url,cache_keys=False,timeout=5)


def verify_memberships(header):
    if not header or not header.startswith('Bearer '): raise HTTPException(401,'로그인이 필요합니다.')
    token=header[7:]
    issuer=os.environ.get('PRISM_JWT_ISSUER');audience=os.environ.get('PRISM_JWT_AUDIENCE')
    key_file=os.environ.get('PRISM_JWT_PUBLIC_KEY_FILE');url=os.environ.get('PRISM_JWKS_URL')
    if not issuer or not audience or not (key_file or url): raise HTTPException(503,'인증 구성이 준비되지 않았습니다.')
    try:
        key=Path(key_file).read_text() if key_file else jwks(url).get_signing_key_from_jwt(token).key
        claims=jwt.decode(token,key,algorithms=['RS256','ES256'],issuer=issuer,audience=audience,options={'require':['sub','exp','iss','aud']})
        subject=claims['sub'];workspace=claims.get(os.environ.get('PRISM_JWT_WORKSPACE_CLAIM','workspace'),subject)
        if not isinstance(subject,str) or not isinstance(workspace,str) or not subject or not workspace or max(len(subject),len(workspace))>200: raise ValueError('Invalid identity')
        memberships=claims.get(os.environ.get('PRISM_JWT_WORKSPACES_CLAIM','workspaces'),[])
        if not isinstance(memberships,list) or len(memberships)>100 or any(not isinstance(item,str) or not item or len(item)>200 for item in memberships):
            raise ValueError('Invalid workspace memberships')
        return subject,workspace,list(dict.fromkeys([workspace,*memberships]))
    except (jwt.PyJWTError,ValueError,OSError) as exc: raise HTTPException(401,'유효하지 않거나 만료된 로그인입니다.') from exc


def verify(header):
    subject,workspace,_=verify_memberships(header)
    return subject,workspace


class WorkspaceMiddleware:
    def __init__(self,app):
        self.app=app
        self.upload_slots=asyncio.Semaphore(int(os.environ.get("PRISM_API_MAX_UPLOADS","1")))
    async def __call__(self,request_scope,receive,send):
        if request_scope['type']!='http':
            return await self.app(request_scope,receive,send)
        if request_scope['path'] in PUBLIC or not request_scope['path'].startswith('/api/'):
            return await self.bounded(request_scope,receive,send)
        from urllib.parse import parse_qs
        from .. import workspaces, storage
        headers={key.decode().lower():value.decode() for key,value in request_scope['headers']}
        selected=parse_qs(request_scope.get('query_string',b'').decode('utf-8','replace'),keep_blank_values=True).get('__workspace',[])
        if len(selected)>1:
            return await JSONResponse({'detail':'Ambiguous workspace selection.'},status_code=400)(request_scope,receive,send)
        try:
            if enabled():
                subject,default,memberships=await run_in_threadpool(verify_memberships,headers.get('authorization'))
                entries=[{'id':item,'name':item} for item in memberships]
            else:
                subject,default='local','local'
                entries=await run_in_threadpool(workspaces.local_entries)
            workspace=selected[0] if selected else default
            if workspace not in {entry['id'] for entry in entries}: raise HTTPException(403,'Workspace access denied.')
            request_scope.setdefault('state',{})['prism_workspaces']=entries
            origin=headers.get('origin');allowed=os.environ.get('PRISM_PUBLIC_ORIGIN','')
            if enabled() and origin and request_scope['method'] not in {'GET','HEAD','OPTIONS'} and (not allowed or origin.rstrip('/')!=allowed.rstrip('/')): raise HTTPException(403,'허용되지 않은 요청 출처입니다.')
        except HTTPException as exc:
            return await JSONResponse({'detail':exc.detail},status_code=exc.status_code)(request_scope,receive,send)
        async def private_send(message):
            if message['type']=='http.response.start':
                message['headers']=[*message.get('headers',[]),(b'cache-control',b'no-store')]
            await send(message)
        from contextlib import nullcontext
        catalog=nullcontext() if enabled() else storage.use_catalog(await run_in_threadpool(workspaces.local_catalog,workspace))
        with scope(subject,workspace),catalog:
            from .. import accounts
            # A suspended default workspace must not lock the user out of other memberships.
            if request_scope['path']=='/api/workspaces' and request_scope['method']=='GET':
                return await self.bounded(request_scope,receive,private_send)
            try:await run_in_threadpool(accounts.ensure_member)
            except HTTPException as exc:return await JSONResponse({'detail':exc.detail},status_code=exc.status_code)(request_scope,receive,private_send)
            return await self.tracked(request_scope,receive,private_send)

    async def tracked(self,request_scope,receive,send):
        from .. import activity
        try:await run_in_threadpool(activity.touch)
        except Exception as exc:
            import logging
            logging.getLogger(__name__).error('Last access write failed (%s)',type(exc).__name__)
        started=time.monotonic();status=500
        async def capture(message):
            nonlocal status
            if message['type']=='http.response.start':status=message['status']
            await send(message)
        try:return await self.bounded(request_scope,receive,capture)
        finally:
            route=request_scope.get('route');template=getattr(route,'path',None)
            # Templates omit user IDs, shared-link tokens, file names and query strings.
            # Polling/readback calls update last access but do not flood action history.
            polling=request_scope['method']=='GET' and (template in {'/api/me','/api/jobs','/api/jobs/{identifier}','/api/operations'} or (template or '').startswith('/api/admin/'))
            if template and template.startswith('/api/') and not polling:
                await run_in_threadpool(activity.safe_record,'request',request_scope['method']+' '+template,status,int((time.monotonic()-started)*1000))

    async def bounded(self,request_scope,receive,send):
        headers={key.decode().lower():value.decode() for key,value in request_scope['headers']}
        upload=request_scope['method']=='POST' and request_scope['path'] in {'/api/datasets','/api/analyze','/api/admin/connections/files'}
        if upload:
            file_limit=5*1024**2 if request_scope['path']=='/api/analyze' else int(os.environ.get('DATA_VIZ_MAX_UPLOAD_BYTES',str(5*1024**3)))
            limit=file_limit+1024**2  # total multipart envelope, not an additional file allowance
        else:
            limit=int(os.environ.get('PRISM_MAX_REQUEST_BYTES',str(16*1024**2)))
        response=JSONResponse({'detail':'요청 본문이 허용 크기를 초과했습니다.'},status_code=413)
        try:
            length=int(headers.get('content-length','0'))
        except ValueError:
            return await JSONResponse({'detail':'Content-Length가 올바르지 않습니다.'},status_code=400)(request_scope,receive,send)
        if length<0:
            return await JSONResponse({'detail':'Content-Length가 올바르지 않습니다.'},status_code=400)(request_scope,receive,send)
        if length>limit: return await response(request_scope,receive,send)
        consumed=0;exceeded=False;replied=False
        deadline=time.monotonic()+max(.001,float(os.environ.get('PRISM_UPLOAD_TOTAL_TIMEOUT_SECONDS','3600')))
        idle=max(.001,float(os.environ.get('PRISM_UPLOAD_IDLE_TIMEOUT_SECONDS','30')))
        async def bounded_receive():
            nonlocal consumed,exceeded,response
            if upload:
                try:
                    remaining=deadline-time.monotonic()
                    if remaining<=0: raise TimeoutError
                    message=await asyncio.wait_for(receive(),timeout=min(idle,remaining))
                except TimeoutError:
                    exceeded=True
                    response=JSONResponse({'detail':'업로드 수신 시간이 초과되었습니다. 다시 시도해 주세요.'},status_code=408)
                    # Preserve Starlette's multipart cleanup path on timeout.
                    raise MultiPartException('Upload receive timed out') from None
            else:
                message=await receive()
            if message['type']=='http.request':
                consumed+=len(message.get('body',b''))
                if consumed>limit:
                    exceeded=True
                    # Starlette closes every already-spooled file for this error.
                    raise MultiPartException('Request body limit exceeded')
            return message
        async def bounded_send(message):
            nonlocal replied
            if exceeded:
                if not replied:
                    replied=True
                    await response(request_scope,receive,send)
                return
            await send(message)
        async def invoke_unpinned():
            nonlocal replied
            try: return await self.app(request_scope,bounded_receive,bounded_send)
            except MultiPartException:
                if not exceeded: raise
                if not replied:
                    replied=True
                    await response(request_scope,receive,send)
        async def invoke():
            from .. import storage
            with storage.pin_scope():
                return await invoke_unpinned()
        if upload:
            if self.upload_slots.locked():
                return await JSONResponse({'detail':'이 API의 업로드가 진행 중입니다. 잠시 후 다시 시도해 주세요.'},status_code=429,headers={'Retry-After':'2'})(request_scope,receive,send)
            async with self.upload_slots: return await invoke()
        return await invoke()
