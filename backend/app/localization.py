"""Workspace defaults and personal locale preferences. Locale never changes data keys."""
import json
import os
from typing import Literal
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,ConfigDict,Field,field_validator
from .cluster.context import identity

Language=Literal['ko','en','ja','zh-CN','de','es','fr','pt','ru','ar','hi','it']
LanguageSetting=Literal['system','ko','en','ja','zh-CN','de','es','fr','pt','ru','ar','hi','it']
UserLanguage=Literal['default','system','ko','en','ja','zh-CN','de','es','fr','pt','ru','ar','hi','it']
SUPPORTED={'ko','en','ja','zh-CN','de','es','fr','pt','ru','ar','hi','it'}
SCHEMA='''CREATE TABLE IF NOT EXISTS prism_locale_settings (
 workspace TEXT PRIMARY KEY,language TEXT NOT NULL,timezone TEXT NOT NULL,revision INTEGER NOT NULL);'''
router=APIRouter(prefix='/api/admin/language',tags=['localization'])
def migrate(conn):conn.execute(SCHEMA)
def settings(conn):
    from .accounts import execute
    row=execute(conn,'SELECT language,timezone,revision FROM prism_locale_settings WHERE workspace=?',(identity().workspace,)).fetchone()
    if not row:
        default=os.environ.get('PRISM_DEFAULT_LANGUAGE','system')
        if default not in SUPPORTED|{'system'}:default='system'
        execute(conn,'INSERT INTO prism_locale_settings VALUES (?,?,?,1) ON CONFLICT(workspace) DO NOTHING',(identity().workspace,default,default_timezone()))
        row=execute(conn,'SELECT language,timezone,revision FROM prism_locale_settings WHERE workspace=?',(identity().workspace,)).fetchone()
    return dict(row)
class Update(BaseModel):
    model_config=ConfigDict(extra='forbid')
    language:LanguageSetting
    timezone:str|None=Field(default=None,max_length=100)
    revision:int=Field(ge=1)
    @field_validator('timezone')
    @classmethod
    def valid_timezone(cls,value):
        if value is not None and value!='system':validate_timezone(value,inherit=False)
        return value
@router.get('')
def get_settings():
    from . import accounts
    accounts.require_admin()
    with accounts.connection() as conn:return settings(conn)
@router.patch('')
def update_settings(spec:Update):
    from . import accounts
    accounts.require_admin()
    with accounts.connection(write=True) as conn:
        accounts.require_admin_in(conn);old=settings(conn)
        if old['revision']!=spec.revision:raise HTTPException(409,'기본 언어 설정이 변경되었습니다. 새로고침 후 다시 저장하세요.')
        accounts.execute(conn,'UPDATE prism_locale_settings SET language=?,timezone=?,revision=revision+1 WHERE workspace=?',(spec.language,spec.timezone or old['timezone'],identity().workspace))
        accounts.audit(conn,identity().subject,'language.update',{'before':{'language':old['language'],'timezone':old['timezone']},'after':{'language':spec.language,'timezone':spec.timezone or old['timezone']}})
        return settings(conn)


def validate_timezone(value,inherit=True):
    if inherit and value in {'default','system'}:return value
    try:ZoneInfo(value)
    except (ZoneInfoNotFoundError,ValueError):raise ValueError('유효한 IANA 시간대를 선택하세요.') from None
    return value

def default_timezone():
    value=os.environ.get('PRISM_DEFAULT_TIMEZONE','system')
    try:return value if value=='system' else validate_timezone(value,inherit=False)
    except ValueError:return 'system'


def translate(key,language):
    """Shared static catalogs; never sends content to an external translator."""
    if language=='ko':return key
    translated=_messages(language).get(key)
    import re
    return translated if translated and not re.search('[가-힣]',translated) else _messages('en').get(key,key)

from functools import lru_cache
@lru_cache(maxsize=12)
def _messages(language):
    from pathlib import Path
    if language not in SUPPORTED or language=='ko':return {}
    folder=Path(__file__).resolve().parents[2]/'frontend'/'src'/'locales'
    if not folder.exists():folder=Path('/app/locales')
    try:return json.loads((folder/(language+'.json')).read_text())
    except (OSError,ValueError):return {}
