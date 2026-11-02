"""Pod startup: fetch administrator-pinned JDBC JARs into ephemeral storage."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import boto3


def prepare():
    entries=json.loads(os.environ.get('PRISM_JDBC_DRIVER_OBJECTS','[]'))
    if not isinstance(entries,list): raise RuntimeError('JDBC driver manifest must be a list')
    root=Path(os.environ.get('PRISM_JDBC_DRIVER_DIR','/app/jdbc-drivers'))
    root.mkdir(parents=True,exist_ok=True)
    bucket=os.environ.get('PRISM_JDBC_DRIVER_BUCKET') or os.environ['PRISM_S3_BUCKET']
    client=boto3.client('s3',endpoint_url=os.environ.get('PRISM_S3_ENDPOINT') or None)
    for entry in entries:
        key=entry.get('key','');expected=entry.get('sha256','')
        name=PurePosixPath(key).name
        if not key or '..' in PurePosixPath(key).parts or not name.endswith('.jar') or len(expected)!=64 or any(char not in '0123456789abcdef' for char in expected): raise RuntimeError('Invalid JDBC driver manifest')
        size=client.head_object(Bucket=bucket,Key=key)['ContentLength']
        if size>256*1024**2: raise RuntimeError('JDBC driver exceeds 256 MiB')
        temporary=root/(name+'.partial');destination=root/name
        digest=hashlib.sha256();copied=0
        body=client.get_object(Bucket=bucket,Key=key)['Body']
        try:
            with temporary.open('wb') as output:
                while chunk:=body.read(1024*1024):
                    copied+=len(chunk)
                    if copied>size: raise RuntimeError('JDBC driver object changed')
                    digest.update(chunk);output.write(chunk)
            if copied!=size or digest.hexdigest()!=expected: raise RuntimeError('JDBC driver checksum mismatch')
            temporary.replace(destination)
        finally:body.close();temporary.unlink(missing_ok=True)

if __name__=='__main__': prepare()
