"""Verify signed identities; arbitrary client workspace headers are never trusted."""
import os
import asyncio
from functools import lru_cache
from pathlib import Path
import jwt
from fastapi import HTTPException
from starlette.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from .context import enabled,scope

PUBLIC={'/api/health','/api/ready','/api/capabilities'}


@lru_cache(maxsize=4)
def jwks(url): return jwt.PyJWKClient(url,cache_keys=False,timeout=5)


def verify(header):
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
        return subject,workspace
    except (jwt.PyJWTError,ValueError,OSError) as exc: raise HTTPException(401,'유효하지 않거나 만료된 로그인입니다.') from exc


class WorkspaceMiddleware:
    def __init__(self,app):
        self.app=app
        self.upload_slots=asyncio.Semaphore(int(os.environ.get("PRISM_API_MAX_UPLOADS","1")))
    async def __call__(self,request_scope,receive,send):
        if request_scope['type']!='http' or not enabled() or request_scope['path'] in PUBLIC:
            return await self.app(request_scope,receive,send)
        headers={key.decode().lower():value.decode() for key,value in request_scope['headers']}
        try:
            subject,workspace=await run_in_threadpool(verify,headers.get('authorization'))
            origin=headers.get('origin');allowed=os.environ.get('PRISM_PUBLIC_ORIGIN','')
            if origin and request_scope['method'] not in {'GET','HEAD','OPTIONS'} and (not allowed or origin.rstrip('/')!=allowed.rstrip('/')): raise HTTPException(403,'허용되지 않은 요청 출처입니다.')
        except HTTPException as exc:
            return await JSONResponse({'detail':exc.detail},status_code=exc.status_code)(request_scope,receive,send)
        async def private_send(message):
            if message['type']=='http.response.start':
                message['headers']=[*message.get('headers',[]),(b'cache-control',b'no-store')]
            await send(message)
        with scope(subject,workspace):
            if request_scope['method']=='POST' and request_scope['path']=='/api/datasets':
                # Bound disk use before Starlette starts spooling the multipart body.
                if self.upload_slots.locked():
                    return await JSONResponse({'detail':'이 API의 업로드가 진행 중입니다. 잠시 후 다시 시도해 주세요.'},status_code=429)(request_scope,receive,private_send)
                async with self.upload_slots: return await self.app(request_scope,receive,private_send)
            return await self.app(request_scope,receive,private_send)
