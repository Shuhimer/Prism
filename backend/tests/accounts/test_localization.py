import pytest
from pydantic import ValidationError
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app import accounts,localization,storage
from app.main import app
from app.cluster.context import scope

@pytest.fixture
def catalog(tmp_path,monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    monkeypatch.delenv('PRISM_DEFAULT_LANGUAGE',raising=False)
    monkeypatch.delenv('PRISM_DEFAULT_TIMEZONE',raising=False)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'workspace.sqlite3')

def test_workspace_locale_revision_and_personal_override(catalog):
    with TestClient(app) as client:
        initial=client.get('/api/language').json()
        assert initial['language']=='system' and initial['timezone']=='system'
        updated=client.patch('/api/admin/language',json={'language':'de','timezone':'Europe/Berlin','revision':initial['revision']})
        assert updated.status_code==200
        assert client.patch('/api/admin/language',json={'language':'ja','revision':initial['revision']}).status_code==409
        profile=client.get('/api/me').json()
        assert profile['preferences']['language']=='default'
        assert profile['preferences']['timezone']=='default'
        assert profile['language_policy']['timezone']=='Europe/Berlin'
        changed=client.patch('/api/me',json={'display_name':'User','preferences':{**profile['preferences'],'language':'ja','timezone':'Asia/Tokyo'},'revision':profile['revision']})
        assert changed.status_code==200
        assert changed.json()['preferences']['timezone']=='Asia/Tokyo'
        assert client.get('/api/language').json()['language']=='de'
        for zone in ['default','Invalid/Zone']:
            assert client.patch('/api/admin/language',json={'language':'en','timezone':zone,'revision':updated.json()['revision']}).status_code==422

def test_workspace_isolation_and_authorization(catalog):
    with scope('member','first'):
        with pytest.raises(HTTPException) as error:localization.update_settings(localization.Update(language='fr',revision=1))
        assert error.value.status_code==403
        assert accounts.language_policy()['language']=='system'
    with scope('member','second'):
        assert accounts.language_policy()['revision']==1

def test_legacy_timezone_and_strict_schedule_zone():
    from app.report_delivery import Schedule
    assert accounts.Preferences(timezone='Asia/Seoul').timezone=='Asia/Seoul'
    assert accounts.Preferences(language='system',timezone='system').timezone=='system'
    for zone in ['default','system','Bogus/Zone']:
        with pytest.raises(ValueError):localization.validate_timezone(zone,inherit=False)
    assert localization.validate_timezone('America/New_York',inherit=False)=='America/New_York'


def test_missing_translation_falls_back_to_english(monkeypatch):
    monkeypatch.setattr(localization,'_messages',lambda language:{'저장':'Save'} if language=='en' else {})
    assert localization.translate('저장','ja')=='Save'
    assert localization.translate('저장','ko')=='저장'


def test_environment_only_seeds_new_workspace(catalog,monkeypatch):
    monkeypatch.setenv('PRISM_DEFAULT_LANGUAGE','es')
    monkeypatch.setenv('PRISM_DEFAULT_TIMEZONE','Europe/Madrid')
    with scope('user','seeded'):
        assert accounts.language_policy()['timezone']=='Europe/Madrid'
    monkeypatch.setenv('PRISM_DEFAULT_LANGUAGE','ja')
    monkeypatch.setenv('PRISM_DEFAULT_TIMEZONE','Asia/Tokyo')
    with scope('user','seeded'):
        assert accounts.language_policy()['language']=='es'
    with scope('user','new'):
        assert accounts.language_policy()['timezone']=='Asia/Tokyo'
    monkeypatch.setenv('PRISM_DEFAULT_TIMEZONE','default')
    with scope('user','invalid'):
        assert accounts.language_policy()['timezone']=='system'
