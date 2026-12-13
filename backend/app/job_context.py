"""Authorized durable-job navigation, without returning worker payloads or secrets."""
import json
from typing import Any
from fastapi import APIRouter, HTTPException
from . import jobs,storage
from .cluster.context import enabled
router=APIRouter(prefix='/api/jobs')

@router.get('/{identifier}/context')
def get_context(identifier: str) -> dict[str, Any]:
    if enabled():
        from .cluster import repository
        row=repository.get(identifier,raw=True)
        job=repository.public(row)
        payload=row['payload']
    else:
        job=jobs.get(identifier)
        with storage.connect() as conn: row=conn.execute('SELECT pins FROM job_dataset_pins WHERE job_id=?',(identifier,)).fetchone()
        payload=json.loads(row[0]) if row else {}
    ids=set()
    def visit(value,key=None):
        if isinstance(value,dict):
            for k,v in value.items(): visit(v,k)
        elif isinstance(value,list):
            for v in value:visit(v,key)
        elif isinstance(value,str) and key in {'identifier','dataset_id','datasetId','left_id','right_id'}:ids.add(value)
    visit(payload)
    inputs=[]
    for value in sorted(ids):
        try:
            actual=(payload.get('_dataset_pins') or {}).get(value,value)
            item=storage.get(actual);inputs.append({'id':actual,'logical_id':value,'name':item['name']})
        except HTTPException:inputs.append({'status':'unavailable'})
    return {'job':job,'inputs':inputs}
