"""Repeated full administrator flows against real JWT APIs, not mocked ACLs."""
import os
from pathlib import Path
from uuid import uuid4
import pytest
from app.cluster import db

@pytest.mark.parametrize('round_number',[2,3,4])
def test_account_full_round(cluster,round_number):
    if os.environ.get('PRISM_BROWSER_TESTS')!='1':pytest.skip('Opt in to actual administrator browser')
    from playwright.sync_api import sync_playwright,expect
    workspace='core-admin-'+uuid4().hex
    with cluster['client'](workspace) as admin,cluster['client'](workspace,18081) as member,cluster['client']('other-'+workspace) as other:
        profile=admin.get('/api/me').json()
        with db.connection() as conn:conn.execute("UPDATE prism_accounts SET role='admin' WHERE workspace=%s AND subject='user'",(workspace,))
        profile=admin.get('/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False)
        assert admin.patch('/api/me',json={k:profile[k] for k in ['display_name','preferences','revision']}).status_code==200
        actor=f'member-{round_number}';member.headers['Authorization']='Bearer '+cluster['token'](workspace,actor)
        assert other.get('/api/admin/accounts').status_code==403
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
            page=browser.new_page(viewport={'width':1500 if round_number!=4 else 780,'height':1050},locale='ko-KR',extra_http_headers={'Authorization':'Bearer '+cluster['token'](workspace)})
            errors=[];posts=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:posts.append(r.url) if r.method=='POST' and r.url.endswith('/api/admin/accounts') else None)
            page.goto('http://127.0.0.1:18080/?view=work');page.get_by_role('button',name='설정 열기',exact=True).click();dialog=page.get_by_role('dialog',name='설정',exact=True)
            if round_number==4:
                # Mobile navigation uses the same accessible SelectField.
                selector=dialog.get_by_role('combobox',name='설정 메뉴',exact=True)
                if selector.count():
                    selector.fill('계정 관리');page.get_by_role('option',name='계정 관리',exact=True).click()
                else:dialog.locator('nav').get_by_role('button',name='계정 관리',exact=True).click()
            else:dialog.locator('nav').get_by_role('button',name='계정 관리',exact=True).click()
            name='A'*80 if round_number==3 else 'Audit member '+str(round_number)
            dialog.get_by_label('등록할 계정 ID',exact=True).fill(actor);dialog.get_by_label('등록할 표시 이름',exact=True).fill(name)
            dialog.locator('form.account-create').evaluate('(form)=>{form.requestSubmit();form.requestSubmit();}')
            row=dialog.locator('.account-list article').filter(has_text=actor);expect(row).to_be_visible(timeout=30000);assert len(posts)==1,posts
            assert member.get('/api/me').status_code==200 and member.get('/api/admin/accounts').status_code==403
            assert any(a['subject']==actor and a['last_seen_at'] for a in admin.get('/api/admin/accounts').json()['accounts'])
            row.get_by_role('button',name='이용 중지',exact=True).click();confirm=dialog.locator('.settings-confirm');confirm.get_by_role('button',name='취소',exact=True).click();assert member.get('/api/me').status_code==200
            row.get_by_role('button',name='이용 중지',exact=True).click();confirm.get_by_role('button',name='변경 적용',exact=True).click();expect(row.get_by_role('button',name='이용 재개',exact=True)).to_be_visible(timeout=30000);assert member.get('/api/me').status_code==403
            row.get_by_role('button',name='이용 재개',exact=True).click();confirm.get_by_role('button',name='변경 적용',exact=True).click();expect(row.get_by_role('button',name='이용 중지',exact=True)).to_be_visible(timeout=30000);assert member.get('/api/me').status_code==200
            if round_number==3:
                row.get_by_role('button',name='관리자로 변경',exact=True).click();confirm.get_by_role('button',name='변경 적용',exact=True).click();expect(row.get_by_role('button',name='구성원으로 변경',exact=True)).to_be_visible(timeout=30000);assert member.get('/api/me').json()['can_manage_accounts']
            else:
                denied=member.post('/api/admin/accounts',json={'subject':'forbidden','display_name':'Forbidden'});assert denied.status_code==403
            directory=Path(os.environ.get('PRISM_AUDIT36_ARTIFACTS',str(cluster['directory']))) / f'31-r{round_number}';directory.mkdir(parents=True,exist_ok=True)
            page.screenshot(path=str(directory/'administrator.png'));assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1');assert not errors,errors
            browser.close()
        assert any(e['target']==actor for e in admin.get('/api/admin/audit').json()['events'])
