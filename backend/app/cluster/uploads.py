"""Actor-scoped direct multipart uploads; the browser never chooses an object key.

Object completion and job submission are recoverable across process loss: the
session ID is stored as S3 metadata and submission has a deterministic idempotency
key. Only server-listed part sizes/ETags are accepted at completion.
"""
import math
import os
from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from psycopg.types.json import Jsonb
from botocore.exceptions import ClientError
from . import blobs, db, repository
from .context import enabled, identity

router = APIRouter(prefix='/api/uploads', tags=['direct-upload'])
PART_SIZE = 16 * 1024**2
SUFFIXES = {'.csv', '.json', '.jsonl', '.ndjson', '.parquet', '.xlsx', '.xls'}
SCHEMA = '''
CREATE TABLE IF NOT EXISTS prism_upload_sessions (
 id TEXT PRIMARY KEY,workspace TEXT NOT NULL,actor TEXT NOT NULL,
 object_key TEXT NOT NULL UNIQUE,upload_id TEXT NOT NULL,filename TEXT NOT NULL,
 expected_size BIGINT NOT NULL,part_size INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'open',
 descriptor JSONB,job_id TEXT,created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 expires_at TIMESTAMPTZ NOT NULL DEFAULT now()+interval '24 hours',
 CHECK(status IN ('open','completed','aborted')));
CREATE INDEX IF NOT EXISTS prism_upload_expiry ON prism_upload_sessions(expires_at) WHERE status='open';
'''


def migrate(conn):
    conn.execute(SCHEMA)


def available():
    return enabled() and os.environ.get('PRISM_DIRECT_UPLOAD_ENABLED', 'false').lower() == 'true'


def require_enabled():
    if not available():
        raise HTTPException(404, '직접 업로드가 구성되지 않았습니다.')


class StartUpload(BaseModel):
    filename: str = Field(min_length=1, max_length=240)
    size: int = Field(gt=0)


def public(row):
    return {'id': row['id'], 'filename': row['filename'], 'size': row['expected_size'],
            'part_size': row['part_size'], 'part_count': math.ceil(row['expected_size']/row['part_size']),
            'status': row['status'], 'expires_at': str(row['expires_at'])}


def session(conn, identifier, lock=True):
    who = identity()
    row = conn.execute('SELECT *,expires_at<=now() AS expired FROM prism_upload_sessions WHERE id=%s AND workspace=%s AND actor=%s' + (' FOR UPDATE' if lock else ''),
                       (identifier, who.workspace, who.subject)).fetchone()
    if not row:
        raise HTTPException(404, '업로드 세션이 없습니다.')
    if row['status'] == 'aborted' or (row['expired'] and row['status'] != 'completed'):
        raise HTTPException(410, '업로드가 만료되었거나 취소되었습니다.')
    return row


@router.post('')
def start(body: StartUpload):
    require_enabled()
    filename = Path(body.filename).name
    if Path(filename).suffix.lower() not in SUFFIXES:
        raise HTTPException(422, '지원하는 데이터 파일 형식을 선택해 주세요.')
    if body.size > int(os.environ.get('DATA_VIZ_MAX_UPLOAD_BYTES',str(5*1024**3))):
        raise HTTPException(413, '업로드 파일 크기 제한을 초과했습니다.')
    who = identity(); identifier = uuid4().hex
    key = blobs.prefix() + 'uploads/' + identifier + Path(filename).suffix.lower()
    upload_id = None
    try:
        with db.connection() as conn:
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,17))',(who.workspace,))
            count = conn.execute("SELECT count(*) AS n FROM prism_upload_sessions WHERE workspace=%s AND status='open' AND expires_at>now()",(who.workspace,)).fetchone()['n']
            if count >= int(os.environ.get('PRISM_MAX_UPLOAD_SESSIONS','8')):
                raise HTTPException(429, '진행 중인 직접 업로드가 너무 많습니다.',headers={'Retry-After':'10'})
            response = blobs.client().create_multipart_upload(Bucket=blobs.bucket(),Key=key,Metadata={'prism-upload-session':identifier})
            upload_id = response['UploadId']
            row = conn.execute('INSERT INTO prism_upload_sessions(id,workspace,actor,object_key,upload_id,filename,expected_size,part_size) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *',
                               (identifier,who.workspace,who.subject,key,upload_id,filename,body.size,PART_SIZE)).fetchone()
            return public(row)
    except BaseException:
        if upload_id:
            try: blobs.client().abort_multipart_upload(Bucket=blobs.bucket(),Key=key,UploadId=upload_id)
            except Exception: pass
        raise


@router.get('/{identifier}')
def read(identifier: str):
    require_enabled()
    with db.connection() as conn:
        return public(session(conn,identifier,False))


@router.post('/{identifier}/parts/{number}')
def part(identifier: str, number: int):
    require_enabled()
    with db.connection() as conn:
        row = session(conn,identifier)
        if row['status'] != 'open': raise HTTPException(409, '이미 완료된 업로드입니다.')
        count = math.ceil(row['expected_size']/row['part_size'])
        if not 1 <= number <= count: raise HTTPException(422, '업로드 part 번호를 확인해 주세요.')
        size = min(row['part_size'],row['expected_size']-(number-1)*row['part_size'])
        url = blobs.client(True).generate_presigned_url('upload_part',Params={'Bucket':blobs.bucket(),'Key':row['object_key'],'UploadId':row['upload_id'],'PartNumber':number,'ContentLength':size},ExpiresIn=900)
        return {'url':url,'size':size,'part_number':number,'expires_in':900}


def completed_object(row):
    try:
        head = blobs.client().head_object(Bucket=blobs.bucket(),Key=row['object_key'])
    except ClientError as exc:
        if str(exc.response.get('Error',{}).get('Code')) in {'404','NoSuchKey','NotFound'}: return None
        raise
    if head.get('Metadata',{}).get('prism-upload-session') != row['id'] or head['ContentLength'] != row['expected_size']:
        raise HTTPException(409, '완료 객체의 소유 세션 또는 크기가 일치하지 않습니다.')
    return {'key':row['object_key'],'size':head['ContentLength'],'etag':head['ETag'],'version':head.get('VersionId')}


def verified_parts(row):
    parts=[];marker=None
    while True:
        args={'Bucket':blobs.bucket(),'Key':row['object_key'],'UploadId':row['upload_id']}
        if marker is not None: args['PartNumberMarker']=marker
        result=blobs.client().list_parts(**args)
        parts.extend(result.get('Parts',[]))
        if not result.get('IsTruncated'): break
        marker=result['NextPartNumberMarker']
    count=math.ceil(row['expected_size']/row['part_size'])
    if len(parts)!=count: raise HTTPException(409, '모든 part 업로드가 완료되어야 합니다.')
    parts.sort(key=lambda p:p['PartNumber'])
    for number,item in enumerate(parts,1):
        expected=min(row['part_size'],row['expected_size']-(number-1)*row['part_size'])
        if item['PartNumber']!=number or item['Size']!=expected:
            raise HTTPException(409, '업로드 part 번호 또는 크기가 일치하지 않습니다.')
    return [{'PartNumber':p['PartNumber'],'ETag':p['ETag']} for p in parts]


@router.post('/{identifier}/complete')
def complete(identifier: str):
    require_enabled()
    with db.connection() as conn:
        row=session(conn,identifier)
        if row['status']=='completed':
            job=conn.execute('SELECT * FROM prism_jobs WHERE id=%s AND workspace=%s',(row['job_id'],identity().workspace)).fetchone()
            if not job: raise HTTPException(404, '업로드 작업이 없습니다.')
            return JSONResponse(repository.public(job),status_code=202)
        descriptor=completed_object(row)
        if descriptor is None:
            parts=verified_parts(row)
            blobs.client().complete_multipart_upload(Bucket=blobs.bucket(),Key=row['object_key'],UploadId=row['upload_id'],MultipartUpload={'Parts':parts})
            descriptor=completed_object(row)
        if descriptor is None: raise HTTPException(503, '완료 객체를 확인할 수 없습니다. 다시 시도해 주세요.')
        # Session, job and outbox commit together, without a nested pool acquisition.
        job=repository.submit('upload',{'filename':row['filename'],'input_object':descriptor},'direct-upload:'+identifier,conn=conn)
        conn.execute("UPDATE prism_upload_sessions SET status='completed',descriptor=%s,job_id=%s WHERE id=%s",(Jsonb(descriptor),job['id'],identifier))
        return JSONResponse(job,status_code=202)


@router.delete('/{identifier}')
def abort(identifier: str):
    require_enabled()
    with db.connection() as conn:
        who=identity()
        row=conn.execute('SELECT * FROM prism_upload_sessions WHERE id=%s AND workspace=%s AND actor=%s FOR UPDATE',(identifier,who.workspace,who.subject)).fetchone()
        if not row: raise HTTPException(404, '업로드 세션이 없습니다.')
        if row['status']=='completed': raise HTTPException(409, '이미 접수된 작업은 작업 취소를 사용해 주세요.')
        if row['status']=='aborted': return {'status':'aborted'}
        try: blobs.client().abort_multipart_upload(Bucket=blobs.bucket(),Key=row['object_key'],UploadId=row['upload_id'])
        except ClientError as exc:
            if exc.response.get('Error',{}).get('Code')!='NoSuchUpload': raise
        # Never delete a completed object here: a previous submit may have committed.
        conn.execute("UPDATE prism_upload_sessions SET status='aborted' WHERE id=%s",(identifier,))
        return {'status':'aborted'}


def expire_sessions(limit=100, dry_run=True):
    """Maintenance entrypoint; dry-run is the default, completed objects remain for reference GC."""
    expired=[]
    with db.connection() as conn:
        rows=conn.execute("SELECT * FROM prism_upload_sessions WHERE status='open' AND expires_at<now() ORDER BY expires_at FOR UPDATE SKIP LOCKED LIMIT %s",(limit,)).fetchall()
        for row in rows:
            expired.append(row['id'])
            if dry_run: continue
            try: blobs.client().abort_multipart_upload(Bucket=blobs.bucket(),Key=row['object_key'],UploadId=row['upload_id'])
            except ClientError as exc:
                if exc.response.get('Error',{}).get('Code')!='NoSuchUpload': raise
            conn.execute("UPDATE prism_upload_sessions SET status='aborted' WHERE id=%s",(row['id'],))
    return {'dry_run':dry_run,'expired_sessions':expired}
